import asyncio
import copy
import json
import logging
import os
import re
import traceback
from typing import Any, Awaitable, Callable, Type, Union

from openai.types.chat import ChatCompletionMessageParam
from pydantic import BaseModel
from shared.schemas import OpenAIMessage, TestCaseAssignment, ToolCall
from shared.utils.reasoning_utils import apply_reasoning_effort_to_completion_params
from shared.utils.vault import get_secret
from shared.utils.verbosity_utils import apply_verbosity_to_completion_params

from ingest_kb_docs.utils import get_current_time_ms
from litmus.agent_session import (
    agent_session_client,
)  # new client for real agent sessions
from litmus.base_agent_config import BaseAgentConfig
from litmus.litmus_models import (
    FailureConditionResponse,
    SimulationResult,
    TestCase,
    TestResult,
    TestResultStatus,
)
from litmus.llm_as_judge.config import LLMAsJudgeConfig, ModelConfig
from litmus.llm_as_judge.constants import TERMINAL_TOOL_CALL_NAMES
from litmus.llm_as_judge.models import (
    ScenarioDistribution,
    SimulatedUserResponse,
    StartSessionRequest,
)
from litmus.llm_as_judge.prompts import (
    CONVERSATION_DEVIATED_TOOL,
    failure_condition_prompt,
    failure_condition_template,
    scenario_distribution_prompt,
    user_simulation_prompt,
    user_simulation_user_message,
)
from litmus.tool_manager import ToolManager
from logger import GlobalLogger

os.environ["OPENAI_API_KEY"] = get_secret("OPENAI_API_KEY")
os.environ["AZURE_API_KEY"] = get_secret("AZURE_API_KEY")
os.environ["ANTHROPIC_API_KEY"] = get_secret("ANTHROPIC_API_KEY")
os.environ["AZURE_API_BASE"] = get_secret("AZURE_API_BASE")
os.environ["AZURE_API_VERSION"] = get_secret("AZURE_API_VERSION")
os.environ["GEMINI_API_KEY"] = get_secret("GEMINI_API_KEY")


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# SMH litellm why are you so stupid at logging stuff
logging.getLogger("litellm").setLevel(logging.CRITICAL)
logging.getLogger("LiteLLM").setLevel(logging.CRITICAL)


class LLMAsJudge:
    def __init__(
        self,
        config: LLMAsJudgeConfig,
        agent_config: BaseAgentConfig,
    ):
        self.config = config
        self.agent_config = agent_config
        self.test_results = []
        self.tool_manager = ToolManager(agent_config)

        # Limit total concurrent simulations across all tests
        self._concurrency_semaphore = asyncio.Semaphore(self.config.batch_size)

    def _normalize_tool_calls(self, tool_calls: list[Any] | None) -> list[dict] | None:
        """
        Normalizes tool calls by removing IDs which can differ between
        actual calls and ideal responses.
        """
        if not tool_calls:
            return None

        normalized_calls = []
        for tool_call in tool_calls:
            # Create a normalized version without the id
            # Start with a copy of the original model
            normalized_dict = tool_call.model_dump(mode="json")
            # Remove the id field
            if "id" in normalized_dict:
                del normalized_dict["id"]
            normalized_calls.append(normalized_dict)

        return normalized_calls

    def _tool_call_key(self, tool_call: ToolCall) -> str:
        """Create a deterministic key for a single tool call.

        Format: <function_name>(<sorted_json_arguments>)
        This avoids issues with JSON dumps producing different key ordering.
        """
        try:
            # The arguments for function calls are stored as a JSON string
            args_dict = json.loads(tool_call.function.arguments)
            # Ensure ordering is deterministic
            args_str = json.dumps(args_dict, sort_keys=True)
        except Exception:
            # Fallback to raw string if parsing fails
            args_str = tool_call.function.arguments

        return f"{tool_call.function.name}({args_str})"

    # ------------------------------------------------------------------
    # Helper: compare two keyed strings where the expected side may contain
    #         '*' masking characters inside the JSON arguments.  A contiguous
    #         block of N stars is treated as a wildcard matching exactly N
    #         characters.
    # ------------------------------------------------------------------

    @staticmethod
    def _keys_match_with_mask(expected_key: str, actual_key: str) -> bool:
        """Return True if *actual_key* matches *expected_key* treating '*' as per-char mask.

        Example:
            expected_key: end_conversation({"reason": "******** satisfied"})
            actual_key:   end_conversation({"reason": "customer satisfied"})
        """
        if "*" not in expected_key:
            # Fast path – no masking at all
            return expected_key == actual_key

        # Build regex where each '*' becomes '.' (single-char wildcard). We
        # preserve the number of stars so the character count must match.
        regex_parts = []
        for ch in expected_key:
            if ch == "*":
                regex_parts.append(".")  # single-character wildcard
            else:
                regex_parts.append(re.escape(ch))

        pattern = "^" + "".join(regex_parts) + "$"
        try:
            return re.fullmatch(pattern, actual_key) is not None
        except re.error:
            # Fallback – if the pattern is invalid, fall back to strict compare
            return expected_key == actual_key

    @property
    def test_cases(self) -> list[TestCase]:
        return self.config.test_cases

    async def call_litellm(
        self,
        messages: list[OpenAIMessage],
        model: ModelConfig,
        response_format: Union[Type[BaseModel], None] = None,
        tools: list[dict] = [],
    ) -> Union[list[OpenAIMessage], BaseModel]:

        # Assertions - Enforce consistency
        assert isinstance(
            messages[0], OpenAIMessage
        ), "Messages must be type OpenAIMessage"
        assert (
            isinstance(response_format, type) or response_format is None
        ), "Response format must be a BaseModel or None"

        # Get LLM response
        from clients.router import router
        
        # Convert messages to dicts
        message_dicts = [message.model_dump() for message in messages]
        
        # Add Anthropic prompt caching on the last user message
        if model.model.is_anthropic():
            # Find the last user message and add cache_control
            for i in range(len(message_dicts) - 1, -1, -1):
                if message_dicts[i]["role"] == "user":
                    content = message_dicts[i]["content"]
                    # Convert string content to content block with cache_control
                    if isinstance(content, str):
                        GlobalLogger.info(f"Adding cache_control to last user message for model: {model.model}")
                        message_dicts[i]["content"] = [{
                            "type": "text",
                            "text": content,
                            "cache_control": {"type": "ephemeral"}
                        }]
                    break
        
        # Build kwargs
        kwargs = {
            "model": model.model,
            "messages": message_dicts,
            "max_retries": self.config.max_retries,
            "response_format": response_format,
            "tools": tools if tools else None,
            "temperature": 0.0,
        }
        
        # Apply reasoning effort using shared helper (handles provider-specific
        # mapping, temperature override, and allowed_openai_params correctly)
        if model.reasoning_effort:
            apply_reasoning_effort_to_completion_params(
                completion_params=kwargs,
                reasoning_effort=model.reasoning_effort,
                model=model.model
            )
        
        # Apply verbosity if configured
        apply_verbosity_to_completion_params(
            completion_params=kwargs,
            verbosity=model.verbosity,
            model=model.model
        )
        
        response = await router.acompletion(**kwargs)

        # Get new raw response
        new_message: ChatCompletionMessageParam = response.choices[0].message

        # Parse response if response_format is provided
        if response_format:
            response_json: dict = json.loads(new_message.content)
            return response_format.model_validate(response_json)

        # Return new messages as a list of OpenAIMessage
        new_openai_message = OpenAIMessage(
            role=new_message.role,
            content=new_message.content,
            tool_calls=(
                [
                    ToolCall(**tool_call.model_dump(mode="json"))
                    for tool_call in new_message.tool_calls
                ]
                if new_message.tool_calls
                else None
            ),
        )
        return messages + [new_openai_message]

    def _format_failure_conditions(
        self, when_to_fail: list[str], for_user_simulation: bool = False
    ) -> str:
        """Format failure conditions for LLM prompts with consistent logic."""
        # Handle legacy string format gracefully
        if isinstance(when_to_fail, str):
            return when_to_fail

        # Filter out empty strings and handle edge cases
        valid_conditions = [
            condition.strip() for condition in when_to_fail if condition.strip()
        ]

        if not valid_conditions or (
            len(valid_conditions) == 1
            and valid_conditions[0].lower() in ["never", "none", ""]
        ):
            return "Never" if for_user_simulation else "No failure conditions specified"

        if len(valid_conditions) == 1:
            return valid_conditions[0]

        # Format as numbered list with appropriate context
        numbered_conditions = [
            f"{i+1}. {condition}" for i, condition in enumerate(valid_conditions)
        ]

        if for_user_simulation:
            return "Test should fail if ANY of the following occurs:\n" + "\n".join(
                numbered_conditions
            )
        else:
            return (
                "ANY of the following conditions (OR logic - test fails if ANY condition is met):\n"
                + "\n".join(numbered_conditions)
            )

    async def _preprocess_user_scenarios(
        self, user_scenario_guide: str, total_simulations: int
    ) -> dict[int, str]:
        """Preprocess user scenario guide to distribute multiple options across simulations.
        
        Returns a mapping of simulation_number -> specific_scenario_text.
        If preprocessing fails or no multiple options detected, returns empty dict
        (caller should use original user_scenario_guide for all simulations).
        """
        if not user_scenario_guide or not user_scenario_guide.strip():
            return {}

        try:
            messages = [
                OpenAIMessage(
                    role="user",
                    content=scenario_distribution_prompt.format(
                        user_scenario_guide=user_scenario_guide,
                        total_simulations=total_simulations,
                    ),
                ),
            ]

            response: ScenarioDistribution = await self.call_litellm(
                messages=messages,
                model=self.config.simulator_model,
                response_format=ScenarioDistribution,
            )

            print("\n--- Scenario Distribution Response ---")
            print(f"{response.model_dump_json(indent=2)}")
            print("--- End Scenario Distribution ---\n")

            if not response.has_multiple_options or not response.options:
                GlobalLogger.info("No multiple options detected in user scenario guide")
                return {}

            total_count = sum(opt.simulation_count for opt in response.options)
            if total_count != total_simulations:
                GlobalLogger.error(
                    f"Scenario distribution counts ({total_count}) don't match total simulations ({total_simulations}). "
                    "Falling back to original scenario for all simulations."
                )
                return {}

            simulation_to_scenario: dict[int, str] = {}
            current_sim = 1
            for option in response.options:
                for _ in range(option.simulation_count):
                    simulation_to_scenario[current_sim] = option.scenario_text
                    current_sim += 1

            GlobalLogger.info(
                f"Distributed {len(response.options)} scenario options across {total_simulations} simulations"
            )
            return simulation_to_scenario

        except Exception as e:
            GlobalLogger.warning(
                f"Failed to preprocess user scenarios: {e}. Falling back to original scenario."
            )
            return {}

    async def _check_failure_condition(
        self, conv_so_far: list[OpenAIMessage], when_to_fail: list[str]
    ) -> tuple[TestResultStatus, str]:
        """Evaluate failure condition and return (status, reasoning)."""
        # Format failure conditions using the helper method
        formatted_conditions = self._format_failure_conditions(
            when_to_fail, for_user_simulation=False
        )

        # Early return for no failure conditions
        if formatted_conditions == "No failure conditions specified":
            return TestResultStatus.PASSED, "No failure conditions specified"

        # Combine conversation history with new assistant messages
        full_conversation_str: str = TestCase.conv_to_str(conv_so_far)

        failure_condition_messages = [
            OpenAIMessage(role="system", content=failure_condition_prompt),
            OpenAIMessage(
                role="user",
                content=failure_condition_template.format(
                    when_to_fail=formatted_conditions,
                    full_conversation_history=full_conversation_str,
                ),
            ),
        ]

        # Get the LLM's assessment of whether the failure condition occurred
        response: FailureConditionResponse = await self.call_litellm(
            messages=failure_condition_messages,
            model=self.config.judge_model,
            response_format=FailureConditionResponse,
        )

        # Determine pass\/fail based on the verdict
        if response.verdict:
            status = TestResultStatus.FAILED
        else:
            status = TestResultStatus.PASSED

        # Join the reasoning lines into a single string for storage
        reasoning = "\n".join(response.reasoning) if response.reasoning else ""

        return status, reasoning

    async def _simulate_user_response(
        self,
        conv_so_far: list[OpenAIMessage],
        variable_store: dict[str, Any],
        test_case: TestCase,
        override_scenario: str | None = None,
    ) -> SimulatedUserResponse:
        """Generate simulated user responses based on the full conversation history from the test case"""

        # get the full transcript of the testcase for the AI to know how to simulate
        full_conv_str = TestCase.conv_to_str(test_case.sample_conversation)

        # Use override scenario if provided, otherwise use the original user_scenario_guide
        user_guidelines = override_scenario if override_scenario else getattr(test_case, "user_scenario_guide", "")
        failure_scenario = self._format_failure_conditions(
            getattr(test_case, "when_to_fail", []), for_user_simulation=True
        )

        simulation_messages = [
            OpenAIMessage(
                role="system",
                content=user_simulation_prompt.format(
                    conversation_transcript=full_conv_str,
                    user_scenario_guidelines=user_guidelines,
                    failure_scenario=failure_scenario,
                ),
            ),
            OpenAIMessage(
                role="user",
                content=user_simulation_user_message.format(
                    current_conversation=TestCase.conv_to_str(conv_so_far)
                ),
            ),
        ]

        print(f"\n{'='*50}")
        print(
            f"Creating user simulation message with model: {self.config.simulator_model.model}"
        )
        print(f"{'='*50}")

        print("\n--- Full conversation transcript ---")
        print(f"{full_conv_str}")
        print("--- End transcript ---\n")

        print("--- User guidelines ---")
        print(f"{user_guidelines}")
        print("--- End guidelines ---\n")

        print("--- Failure scenario ---")
        print(f"{failure_scenario}")
        print("--- End failure scenario ---\n")

        print("--- Current conversation ---")
        print(f"{TestCase.conv_to_str(conv_so_far)}")
        print("--- End current conversation ---\n")

        # Get simulated user response
        response = await self.call_litellm(
            messages=simulation_messages,
            model=self.config.simulator_model,
            tools=[CONVERSATION_DEVIATED_TOOL],
            response_format=None,
        )

        # Extract the new message (last in the response)
        simulated_message = response[-1]

        print("\n--- Simulated user response ---")
        print(f"{simulated_message.content}")
        print("--- End response ---\n")

        # if there are tool calls, return that and the conversation_deviated flag
        if simulated_message.tool_calls:
            return SimulatedUserResponse(
                conversation_deviated=True,
                messages=[
                    OpenAIMessage(
                        role="user",
                        content="",  # this content is useless anyways
                        variable_store=variable_store,
                    )
                ],
                reason=json.loads(simulated_message.tool_calls[0].function.arguments)[
                    "reason"
                ],
            )

        simulated_message = OpenAIMessage(
            role="user",
            content=simulated_message.content,
            variable_store=variable_store,
            timestamp=get_current_time_ms(),
        )

        return SimulatedUserResponse(
            conversation_deviated=False, messages=[simulated_message]
        )

    async def _run_single_simulation(
        self, test_case: TestCase, simulation_number: int, override_scenario: str | None = None
    ) -> SimulationResult:
        """Run a single simulation of a test case"""
        print(f"Running simulation {simulation_number} for test case: {test_case.id}")
        if override_scenario:
            print(f"Using override scenario: {override_scenario[:100]}...")
        formatted_failure_condition = self._format_failure_conditions(
            test_case.when_to_fail, for_user_simulation=True
        )
        print(f"Failure condition: {formatted_failure_condition}")

        # Build a global mapping of tool calls to expected responses across all steps
        tool_call_to_response_map: dict[str, OpenAIMessage] = {}
        for i, message in enumerate(test_case.sample_conversation):
            if message.tool_calls and i < len(test_case.sample_conversation) - 1:
                # For each individual tool call present, map its deterministic key to the response message
                for tc in message.tool_calls:
                    key = self._tool_call_key(tc)

                    # Try to locate the specific response message for this tool call
                    response_msg: OpenAIMessage | None = None
                    for subsequent_msg in test_case.sample_conversation[i + 1 :]:
                        # Prefer messages that explicitly reference the tool call via id
                        if (
                            subsequent_msg.tool_call_id
                            and subsequent_msg.tool_call_id == tc.id
                        ):
                            response_msg = subsequent_msg
                            break
                        # Fallback: if role is 'tool' and only one tool call exists, assume it's the response
                        if (
                            subsequent_msg.role == "tool"
                            and not subsequent_msg.tool_call_id
                        ):
                            response_msg = subsequent_msg
                            break

                    # If still not found, default to the immediate next message
                    if response_msg is None and i + 1 < len(
                        test_case.sample_conversation
                    ):
                        response_msg = test_case.sample_conversation[i + 1]

                    tool_call_to_response_map[key] = response_msg

        conv_so_far: list[OpenAIMessage] = []
        max_steps = test_case.max_steps
        index = 0

        # Add messages until we hit a user message
        while (
            index < len(test_case.sample_conversation)
            and test_case.sample_conversation[index].role == "tool"
        ):
            index += 1

        while (
            index < len(test_case.sample_conversation)
            and test_case.sample_conversation[index].role != "user"
        ):
            conv_so_far.append(test_case.sample_conversation[index])
            index += 1

        # Seed variable store with overrides (deepcopy to avoid accidental mutations)
        current_variable_store: dict[str, Any] = copy.deepcopy(
            test_case.assignment.variable_store_overrides
        )

        GlobalLogger.info(
            f"Starting simulation with variable store: {current_variable_store}"
        )

        # ---------------------------------------------------------------
        # Start real agent session via Agents-service HTTP API
        # ---------------------------------------------------------------

        session_init = await agent_session_client.start_session(
            StartSessionRequest(
                agent_config={
                    **self.agent_config.model_dump(mode="json"),
                },
                tool_response_map={
                    k: v.model_dump(mode="json")
                    for k, v in tool_call_to_response_map.items()
                },
                transcript=conv_so_far,
                # Pass per-test-case assignment with overrides
                assignment=TestCaseAssignment(
                    real_tool_allow_list=test_case.assignment.real_tool_allow_list,
                    variable_store_overrides=current_variable_store,
                    run_initialization_code=test_case.assignment.run_initialization_code,
                    initialization_values=test_case.assignment.initialization_values,
                ),
            )
        )
        session_id = session_init.session_id

        for i in range(index, index + max_steps):
            if i < len(test_case.sample_conversation):
                if test_case.sample_conversation[i].variable_store:
                    current_variable_store.update(
                        test_case.sample_conversation[i].variable_store
                    )

            else:
                # beyond scripted conversation – keep latest store
                pass

            # Simulate user response based on full conversation history from the test case
            simulated_user_response: SimulatedUserResponse = (
                await self._simulate_user_response(
                    conv_so_far,
                    current_variable_store,
                    test_case,
                    override_scenario=override_scenario,
                )
            )

            if simulated_user_response.conversation_deviated:
                # messages in the transcript and delegate to helper.
                conv_so_far.extend(simulated_user_response.messages)

                print(
                    f"Conversation deviated from the expected transcript (user side). Reason: {simulated_user_response.reason}"
                )

                # Ensure the agent session is terminated before returning to avoid leaks
                try:
                    await agent_session_client.end_session(session_id=session_id)
                except Exception as e:
                    GlobalLogger.warning(f"Error ending agent session {session_id}: {e}")
                return await self._handle_deviation(
                    conv_so_far=conv_so_far,
                    deviation_reason=simulated_user_response.reason,
                    when_to_fail=test_case.when_to_fail,
                    session_id=session_id,
                )

            # Add the simulated user messages to the conversation history
            conv_so_far.extend(simulated_user_response.messages)

            # ---------------------------------------------
            # Run a single step via session API
            # ---------------------------------------------

            result = await agent_session_client.run_step(
                session_id=session_id,
                user_messages=simulated_user_response.messages,
            )
            assistant_responses = result.assistant_messages
            store_updates = result.variable_store_updates
            conversation_terminated = result.conversation_terminated

            # Update variable store with any server-provided updates
            current_variable_store.update(store_updates)

            # --------------------------------------------------
            # Conversation deviation / terminal tool call checks
            # --------------------------------------------------

            # Detect terminal tool calls
            terminal_tool_calls_present = [
                tc
                for msg in assistant_responses
                if msg.tool_calls
                for tc in msg.tool_calls
                if tc.function.name in TERMINAL_TOOL_CALL_NAMES
            ]

            if terminal_tool_calls_present:
                conversation_terminated = True

            # Detect unmatched tool calls (excluding terminal tool calls)
            # Additionally, skip deviation for calls whose names are in the allow list
            allowed_tool_names: list[str] = test_case.assignment.real_tool_allow_list
            unmatched_keys: list[str] = []
            for msg in assistant_responses:
                if not msg.tool_calls:
                    continue
                for tc in msg.tool_calls:
                    # Skip terminal tool calls from unmatched detection. These are
                    # allowed to appear even if not present in the sample transcript.
                    if tc.function.name in TERMINAL_TOOL_CALL_NAMES:
                        continue
                    # Skip tool calls that are explicitly allow-listed for real execution
                    if tc.function.name in allowed_tool_names:
                        continue

                    key = self._tool_call_key(tc)

                    # Check against each expected key with masking support
                    matched = False
                    for expected_key in tool_call_to_response_map.keys():
                        if self._keys_match_with_mask(expected_key, key):
                            matched = True
                            break

                    if not matched:
                        unmatched_keys.append(key)

            if unmatched_keys:
                # Mark deviation and exit
                deviation_reason = (
                    "Assistant made unexpected tool calls that don't match any ideal response: "
                    + ", ".join(unmatched_keys)
                )

                conv_so_far.extend(assistant_responses)

                # Ensure the agent session is terminated before returning to avoid leaks
                try:
                    await agent_session_client.end_session(session_id=session_id)
                except Exception as e:
                    GlobalLogger.warning(f"Error ending agent session {session_id}: {e}")
                return await self._handle_deviation(
                    conv_so_far=conv_so_far,
                    deviation_reason=deviation_reason,
                    when_to_fail=test_case.when_to_fail,
                    session_id=session_id,
                )

            # Check for assistant-side conversation deviation
            # Legacy deviation handling above replaced

            # If conversation terminated, exit the loop (test case will be marked as passed if no failures so far)
            if conversation_terminated:
                print(
                    "Conversation terminated with terminal tool call. Exiting test loop."
                )
                # Ensure the final assistant message (containing the terminal tool call) is captured
                conv_so_far.extend(assistant_responses)
                # will evaluate everything one final time
                break

            # Add the messages to the conversation history for next step
            conv_so_far.extend(assistant_responses)

        # Clean up session (retrieve final transcript for completeness)
        try:
            end_result = await agent_session_client.end_session(
                session_id=session_id
            )
            transcript = end_result.transcript
            # Ensure conv_so_far matches server transcript (for evaluation)
            conv_so_far = transcript
        except Exception as e:
            GlobalLogger.warning(f"Error ending agent session {session_id}: {e}")

        # check correctness after the conversation is complete
        status, status_reasoning = await self._check_failure_condition(
            conv_so_far=conv_so_far, when_to_fail=test_case.when_to_fail
        )

        return SimulationResult(
            status=status,
            status_reasoning=status_reasoning,
            generated_conversation=conv_so_far,
            session_id=session_id,
        )

    async def _run_single_simulation_with_semaphore(
        self, test_case: TestCase, simulation_number: int, override_scenario: str | None = None
    ) -> SimulationResult:
        """Run a single simulation under the global concurrency limit."""
        async with self._concurrency_semaphore:
            return await self._run_single_simulation(test_case, simulation_number, override_scenario)

    async def _run_single_test(self, test_case: TestCase) -> TestResult:
        """Run a single test with multiple simulations in parallel"""
        print(
            f"Running test case: {test_case.id} with {test_case.simulations_per_run} simulations in parallel"
        )

        test_result: TestResult = TestResult(
            id=test_case.id,
            description=test_case.description,
            metadata=test_case.metadata,
            simulation_results=[],
        )

        # Preprocess user scenarios to distribute across simulations
        user_scenario_guide = getattr(test_case, "user_scenario_guide", "")
        scenario_distribution = await self._preprocess_user_scenarios(
            user_scenario_guide, test_case.simulations_per_run
        )

        # Semaphore-guarded tasks with distributed scenarios
        simulation_tasks = [
            self._run_single_simulation_with_semaphore(
                test_case,
                simulation_num,
                override_scenario=scenario_distribution.get(simulation_num),
            )
            for simulation_num in range(1, test_case.simulations_per_run + 1)
        ]

        # Run all simulations in parallel
        print(f"Starting {len(simulation_tasks)} simulations in parallel...")
        simulation_results = await asyncio.gather(
            *simulation_tasks, return_exceptions=True
        )

        # Process results and handle any exceptions
        for simulation_num, result in enumerate(simulation_results, 1):
            if isinstance(result, Exception):
                print(f"Error in simulation {simulation_num} for test case {test_case.id}: {str(result)}, traceback: {traceback.format_exc()}")
                # Create a failed simulation result for the error
                error_simulation = SimulationResult(
                    status=TestResultStatus.FAILED,
                    status_reasoning="Simulation failed - please contact Giga team if this persists",
                    generated_conversation=[],
                )
                test_result.simulation_results.append(error_simulation)
            else:
                test_result.simulation_results.append(result)
                print(
                    f"Simulation {simulation_num} completed with status: {result.status}"
                )

        print(f"All simulations completed for test case: {test_case.id}")
        return test_result

    async def run(self):
        """Run the tests in sequential batches"""
        chunks = [
            self.test_cases[i : i + self.config.batch_size]
            for i in range(0, len(self.test_cases), self.config.batch_size)
        ]

        print(f"Running {len(chunks)} batches of {self.config.batch_size} tests")

        # Run batches sequentially
        test_results = []
        for chunk in chunks:
            # Process one batch at a time
            batch_results = await self._run_batch(chunk)
            test_results.extend(batch_results)

        return test_results

    async def run_streaming(
        self,
        on_test_result: Callable[[TestResult], Awaitable[None]] | None = None,
    ) -> list[TestResult]:
        """Run tests and stream each TestResult as soon as it finishes.

        If ``on_test_result`` is provided, it will be awaited for each completed test result.
        Returns the full list of results upon completion.
        """
        chunks = [
            self.test_cases[i : i + self.config.batch_size]
            for i in range(0, len(self.test_cases), self.config.batch_size)
        ]

        print(f"Running {len(chunks)} batches of {self.config.batch_size} tests (streaming)")

        all_results: list[TestResult] = []

        # Process batches sequentially to respect batch_size limits
        for chunk in chunks:
            # Safe wrapper to guarantee a TestResult per input test
            async def _safe_run_single_test(tc: TestCase) -> TestResult:
                try:
                    return await self._run_single_test(tc)
                except Exception as e:
                    GlobalLogger.error(f"Error running test case {tc.id}: {e}, traceback: {traceback.format_exc()}")
                    error_simulation = SimulationResult(
                        status=TestResultStatus.FAILED,
                        status_reasoning=(
                            "Simulation failed - please contact Giga team if this persists"
                        ),
                        generated_conversation=[],
                    )
                    return TestResult(
                        id=tc.id,
                        description=tc.description,
                        metadata=tc.metadata,
                        simulation_results=[error_simulation],
                    )

            # Create tasks for the current batch using the safe wrapper
            tasks: list[asyncio.Task[TestResult]] = [
                asyncio.create_task(_safe_run_single_test(test)) for test in chunk
            ]

            # As each task completes, emit the result
            try:
                for completed in asyncio.as_completed(tasks):
                    test_result: TestResult = await completed
                    all_results.append(test_result)
                    if on_test_result is not None:
                        await on_test_result(test_result)
            # on local env, we need to cancel the tasks if the user cancels the run
            except asyncio.CancelledError:
                for task in tasks:
                    if not task.done():
                        task.cancel()
                raise

        return all_results

    async def _run_batch(self, batch: list[TestCase]):
        return await asyncio.gather(*[self._run_single_test(test) for test in batch])

    async def _handle_deviation(
        self, conv_so_far: list[OpenAIMessage], deviation_reason: str, when_to_fail: str, session_id: str | None = None
    ) -> SimulationResult:
        """Centralised logic for handling conversation deviation.

        1. Evaluate the failure condition on the current conversation.
        2. If failure condition is met – return FAILED with the judge reasoning.
        3. Otherwise – return DEVIATED with the provided deviation reason.
        """
        print(
            f"Handling deviation with reason: {deviation_reason} and checking for failure condition: {when_to_fail}"
        )
        # Evaluate failure condition even after deviation
        status, status_reasoning = await self._check_failure_condition(
            conv_so_far=conv_so_far, when_to_fail=when_to_fail
        )

        if status == TestResultStatus.FAILED:
            # Propagate failure with the judge's reasoning
            return SimulationResult(
                status=TestResultStatus.FAILED,
                status_reasoning=status_reasoning,
                generated_conversation=conv_so_far,
                session_id=session_id,
            )

        # Otherwise keep deviated status but combine deviation reason with pass reasoning
        combined_reasoning = f"Deviation: {deviation_reason}\n\nFailure condition evaluation (PASSED): {status_reasoning}"
        return SimulationResult(
            status=TestResultStatus.DEVIATED,
            status_reasoning=combined_reasoning,
            generated_conversation=conv_so_far,
            session_id=session_id,
        )
