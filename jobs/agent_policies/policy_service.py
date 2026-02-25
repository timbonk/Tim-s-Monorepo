import asyncio
import difflib
import time
from dataclasses import dataclass
from logging import getLogger
from traceback import format_exc
from typing import Dict, List, Optional

from shared.enums import Models
from shared.schemas import OpenAIMessage

from agent_policies.blocknote_utils import find_block_note_ids_for_contradictions
from agent_policies.patch_prompt_service import PatchPromptService
from agent_policies.policy_models import (
    AgentPolicyType,
    AgentType,
    BlockNote,
    BlockNoteContradictionResponse,
    BlockNoteMarkdown,
    BlockNoteMarkdownType,
    BlockNotePolicyContradiction,
    ContradictingFactBlockNote,
    ContradictionStatus,
    PolicyContradiction,
    PolicyUpdateRequest,
    SystemPromptStatus,
    TransferReason,
)
from agent_policies.prompts import NEW_PROMPT_POLICY_TO_SYSTEM_PROMPT
from agent_policies.prompts.contradiction_prompt import CONTRADICTION_PROMPT
from agent_policies.prompts.policy_user_prompt import POLICY_USER_MESSAGE
from agent_policies.prompts.voice_response_guidelines import (
    VOICE_RESPONSE_GUIDELINES,
    VOICE_RESPONSE_SEPARATOR,
)
from agent_policies.sectional_prompt_service import SectionalPromptService, SystemPromptConfig
from clients.giga_support import giga_support_client
from clients.litellm import LiteLLMClient
from constants import TRANSFER_CONVERSATION_TOOL_CALL_NAME
from litmus.default_actions import DEFAULT_TOOL_NAMES

logger = getLogger(__name__)


@dataclass
class BlockChange:
    """Represents a change detected between two BlockNotes (or a missing/added one)."""

    block_id: str  # identifier we can later use for targeted replacement
    section_name: str
    old_markdown: str | None  # None if newly added
    new_markdown: str | None  # None if removed


class PolicyService:
    @staticmethod
    async def run(request: PolicyUpdateRequest) -> None:
        try:
            start_time = time.time()
            logger.info(
                f"Running policy update for agent {request.agent_id} in org {request.org_id} with current system prompt {request.current_system_prompt} for agent type {request.agent_type}"
            )

            change: BlockChange | None = None
            if request.old_policy is not None:
                changes: List[BlockChange] = PolicyService._compute_block_level_diff(
                    request.old_policy, request.new_policy
                )
                if PolicyService._is_minor_change(changes):
                    logger.info("Minor change detected – using patch_prompt_service")
                    change = changes[0]

            # Get the new policy content (all sections)
            policy_content: str = PolicyService.get_full_policy_content(
                request.new_policy, request.transfer_reasons
            )

            # Launch this immediately to set the contradiction status to PROCESSING,
            # otherwise, the system prompt could be updated before this is set to PROCESSING,
            # and the front end will never fetch the contradictions.
            await giga_support_client.update_contradiction_status(
                agent_id=request.agent_id,
                org_id=request.org_id,
                status=ContradictionStatus.PROCESSING,
            )
            contradiction_task = asyncio.create_task(
                PolicyService._contradiction_worker(
                    request=request, policy_content=policy_content
                )
            )

            # build system prompt (legacy full prompt), policy config, and sectional config
            build_start = time.time()

            new_system_prompt, system_prompt_config = await asyncio.gather(
                PolicyService.generate_system_prompt(
                    change=change,
                    current_system_prompt=request.current_system_prompt,
                    policy_content=policy_content,
                    agent_type=request.agent_type,
                    org_name=request.org_name,
                ),
                SectionalPromptService.generate_system_prompt_config(
                    policy=request.new_policy,
                    agent_actions=request.actions,
                    executable_code_blocks=request.executable_code_blocks,
                    transfer_reasons=request.transfer_reasons,
                    org_name=request.org_name,
                    agent_type=request.agent_type,
                    enabled=request.sectional_config_enabled,
                ),
            )
            build_end = time.time()
            logger.info(
                f"TIMING: Prompt build took {build_end - build_start:.2f}s"
            )

            await PolicyService._update_agent_policy(
                new_system_prompt=new_system_prompt,
                agent_id=request.agent_id,
                org_id=request.org_id,
                system_prompt_config=system_prompt_config,
            )
            await contradiction_task

            total_end_time = time.time()
            logger.info(
                f"TIMING: Total policy update took {total_end_time - start_time:.2f}s; Policy update completed for agent {request.agent_id} in org {request.org_id}"
            )
        except Exception as e:
            await giga_support_client.report_policy_update_status(
                agent_id=request.agent_id,
                org_id=request.org_id,
                status=SystemPromptStatus.ERROR,
            )
            logger.error(f"Error updating agent policy: {e} \n\n {format_exc()}")

    @staticmethod
    async def _contradiction_worker(request: PolicyUpdateRequest, policy_content: str):
        """Background task that performs contradiction analysis and persists results."""
        try:
            start_time = time.time()

            contradictions = await PolicyService._check_for_contradictions(
                policy_content, request
            )

            unauthorized_responses: List[BlockNoteContradictionResponse] = []
            approved_functions = (
                DEFAULT_TOOL_NAMES
                + request.action_names
                + request.executable_code_names
            )
            approved_variables = request.variable_names

            for section in request.new_policy.all_public_block_notes:
                unauthorized_responses.extend(
                    PolicyService._get_unauthorized_references(
                        block_note=section,
                        approved_functions=approved_functions,
                        approved_variables=approved_variables,
                    )
                )

            enhanced_contradictions: BlockNotePolicyContradiction | None = None
            if contradictions and contradictions.contradictions:
                enhanced_contradictions = find_block_note_ids_for_contradictions(
                    policy=request.new_policy,
                    contradictions=contradictions,
                )

            if unauthorized_responses:
                if enhanced_contradictions:
                    enhanced_contradictions.contradictions.extend(
                        unauthorized_responses
                    )
                else:
                    enhanced_contradictions = BlockNotePolicyContradiction(
                        contradictions=unauthorized_responses,
                        confusion_rating=0,
                        notes="",
                    )

            await giga_support_client.update_contradiction_status(
                agent_id=request.agent_id,
                org_id=request.org_id,
                status=ContradictionStatus.COMPLETED,
                contradictions=enhanced_contradictions,
            )

            total_end = time.time()
            logger.info(
                f"TIMING: Total contradiction worker took {total_end - start_time:.2f}s. Contradiction worker completed"
            )

        except Exception as e:
            logger.error(f"Contradiction worker error: {e} \n {format_exc()}")
            await giga_support_client.update_contradiction_status(
                agent_id=request.agent_id,
                org_id=request.org_id,
                status=ContradictionStatus.ERROR,
            )

    @staticmethod
    def _policy_has_changes(
        old_policy: AgentPolicyType, new_policy: AgentPolicyType
    ) -> bool:
        return old_policy != new_policy

    @staticmethod
    def _create_diff(old_text: str, new_text: str) -> str:
        """Create a human-readable diff between old and new text"""
        old_lines = old_text.splitlines()
        new_lines = new_text.splitlines()
        diff = difflib.unified_diff(old_lines, new_lines, lineterm="", n=2)
        return "\n".join(diff)

    @staticmethod
    def _get_transfer_reasons_content(
        transfer_reasons: Optional[List[TransferReason]] = None,
    ) -> str:
        """
        Returns a string with all transfer reasons formatted as markdown.
        """
        if not transfer_reasons:
            return ""

        transfer_reasons_content = f"\n\n# Transfer Reasons\nAny time you call the {TRANSFER_CONVERSATION_TOOL_CALL_NAME}(reason: str) tool, you must use one of the following reasons. You cannot use any other reason.\n"
        for reason in transfer_reasons:
            transfer_reasons_content += (
                f"- Reason: '{reason.name}': {reason.description}\n"
            )
        return transfer_reasons_content

    @staticmethod
    def get_full_policy_content(
        policy: AgentPolicyType,
        transfer_reasons: Optional[List[TransferReason]] = None,
        add_supporting_docs: bool = True,
    ) -> str:
        """
        Extracts the full content of all policy sections.
        Returns a string with all policy content formatted as markdown.
        """
        policy_content = ""

        if policy.overrides and policy.overrides.markdown:
            policy_content += f"File Name=[{policy.overrides.name}]\n\n{policy.overrides.markdown}\n\n"

        # Add scenarios
        for i, scenario in enumerate(policy.scenarios):
            if scenario.markdown:
                policy_content += (
                    f"File Name=[{scenario.name}]\n\n{scenario.markdown}\n\n"
                )
        
        # TODO: supporting docs are currently saved as a “scenario” in the system prompt.
        # Eventually, supporting docs should be powered via DPI and removed from the system prompt entirely.
        if add_supporting_docs:
            # Add supporting docs
            for i, document in enumerate(policy.supporting_docs):
                if document.markdown:
                    policy_content += (
                        f"File Name=[{document.name}]\n\n{document.markdown}\n\n"
                    )

        # Add rules, and messaging sections if they exist
        if policy.rules and policy.rules.markdown:
            policy_content += (
                f"File Name=[{policy.rules.name}]\n\n{policy.rules.markdown}\n\n"
            )

        if transfer_reasons:
            transfer_reasons_content: str = PolicyService._get_transfer_reasons_content(
                transfer_reasons
            )
            policy_content += transfer_reasons_content

        if policy.brand and policy.brand.markdown:
            policy_content += f"File Name=[{policy.brand.name}]\n\n{policy.brand.markdown}\n\n"

        return policy_content

    @staticmethod
    async def generate_full_system_prompt(policy_content: str) -> str:
        """
        Generates a complete system prompt from scratch using the full policy content.

        Args:
            policy_content: The formatted content of all policy sections
            agent_type: The type of agent to generate the prompt for

        Returns:
            The complete system prompt generated from scratch
        """
        user_message = POLICY_USER_MESSAGE.format(policy_content=policy_content)

        logger.info(
            f"\n\n\n User message for generation from scratch: {user_message} \n\n\n"
        )

        messages: list[OpenAIMessage] = [
            OpenAIMessage(role="system", content=NEW_PROMPT_POLICY_TO_SYSTEM_PROMPT),
            OpenAIMessage(role="user", content=user_message),
        ]

        try:
            response = await LiteLLMClient.get_gemini_thinking_regular_response(
                messages=messages,
                metadata={
                    "pipeline": "policy_prompt_build",
                },
                timeout=240
            )
            return response
        except Exception as e:
            logger.error(f"LLM failed in generate_full_system_prompt: {e}")
            # Re-raise to trigger proper error handling upstream
            raise ValueError(f"System prompt generation failed: {e}") from e

    @staticmethod
    async def generate_system_prompt(
        agent_type: AgentType,
        change: BlockChange | None,
        current_system_prompt: str | None = None,
        policy_content: str | None = None,
        org_name: str | None = None,
    ) -> str:
        """
        Wrapper to generate the system prompt, using patching if a change is available,
        otherwise generating from scratch.
        """
        response_guidelines = ""
        if agent_type == AgentType.VOICE:
            response_guidelines = VOICE_RESPONSE_GUIDELINES.format(
                voice_response_separator=VOICE_RESPONSE_SEPARATOR, org_name=org_name
            )
        system_prompt: str | None = None

        if change and current_system_prompt:
            if current_system_prompt.rstrip().endswith(response_guidelines.rstrip()):
                current_system_prompt = current_system_prompt.replace(
                    response_guidelines, ""
                ).rstrip()
                try:
                    # Use PatchPromptService to apply the patch for minor changes
                    system_prompt = await PatchPromptService.apply_patch(
                        current_prompt=current_system_prompt,
                        section_name=change.section_name,
                        new_markdown=change.new_markdown,
                        old_markdown=change.old_markdown,
                    )
                except Exception as e:
                    logger.warning(
                        f"PatchPromptService failed: {e}. Falling back to full generation."
                    )

        if not system_prompt and policy_content:
            # Fallback to full system prompt generation
            system_prompt = await PolicyService.generate_full_system_prompt(
                policy_content
            )

        if not system_prompt:
            raise ValueError("Unable to generate system prompt")

        # Add response guidelines
        system_prompt += f"\n\n{response_guidelines}".rstrip()
        return system_prompt

    @staticmethod
    async def _update_agent_policy(
        new_system_prompt: str,
        agent_id: str,
        org_id: str,
        contradictions: Optional[BlockNotePolicyContradiction] = None,
        system_prompt_config: Optional[SystemPromptConfig] = None,
    ) -> AgentPolicyType:
        await giga_support_client.update_agent_policy(
            new_system_prompt=new_system_prompt,
            agent_id=agent_id,
            org_id=org_id,
            contradictions=contradictions,
            system_prompt_config=system_prompt_config.model_dump(mode="json") if system_prompt_config else None,
        )

    @staticmethod
    async def _check_for_contradictions(
        policy_content: str, request: PolicyUpdateRequest
    ) -> PolicyContradiction:
        """Run the LLM prompt that only checks for logical contradictions / clarity."""
        start_time = time.time()

        messages: list[OpenAIMessage] = [
            OpenAIMessage(role="system", content=CONTRADICTION_PROMPT),
            OpenAIMessage(
                role="user",
                content=f"""
 Policy Content:
 {policy_content}
 """,
            ),
        ]

        llm_start_time = time.time()
        try:
            response = await LiteLLMClient.get_structured_response(
                model=Models.GEMINI_2_5_PRO.value,
                messages=messages,
                reasoning_effort="high",
                response_model=PolicyContradiction,
                metadata={
                    "pipeline": "policy_contradictions",
                    "agent_id": request.agent_id,
                    "org_id": request.org_id,
                },
            )
        except Exception as e:
            logger.error(f"LLM failed in _check_for_contradictions: {e}")
            # Re-raise to trigger proper error status reporting in _contradiction_worker
            raise RuntimeError(f"Contradiction analysis failed: {e}") from e

        end_time = time.time()
        logger.info(f"Contradiction response from Gemini: {response}")
        logger.info(
            f"Contradiction check completed in {end_time - start_time:.2f}s (LLM: {end_time - llm_start_time:.2f}s)"
        )
        return response

    @staticmethod
    def find_block_note_ids_for_contradictions(
        policy: AgentPolicyType, contradictions: PolicyContradiction
    ) -> BlockNotePolicyContradiction:
        """
        Find the BlockNote IDs for each contradiction in the policy.

        Args:
            policy: The agent policy containing all block notes
            contradictions: The contradictions returned from Gemini

        Returns:
            BlockNotePolicyContradiction with enhanced BlockNoteContradictionResponse objects
        """
        if not contradictions or not contradictions.contradictions:
            return BlockNotePolicyContradiction(
                contradictions=[],
                confusion_rating=(
                    contradictions.confusion_rating if contradictions else 0
                ),
                notes=contradictions.notes if contradictions else "",
            )

        # Create a new BlockNotePolicyContradiction object with enhanced facts
        enhanced_contradictions = []

        for contradiction in contradictions.contradictions:
            enhanced_facts = []

            for fact in contradiction.contradicting_facts:
                # Search through all policy sections
                block_note_id = None

                # Normalize the section name for comparison
                section_name = fact.scenario_name.lower().strip()

                # Search in scenarios
                for scenario in policy.scenarios:
                    if scenario.name.lower().strip() == section_name:
                        block_note_id = PolicyService._find_block_note_with_text(
                            scenario, fact.exact_string_match
                        )
                        if block_note_id:
                            break

                # Search in supporting docs if not found in scenarios
                if not block_note_id:
                    for doc in policy.supporting_docs:
                        if doc.name.lower().strip() == section_name:
                            block_note_id = PolicyService._find_block_note_with_text(
                                doc, fact.exact_string_match
                            )
                            if block_note_id:
                                break

                # Search in rules if not found yet
                if not block_note_id and policy.rules and section_name == "rules":
                    block_note_id = PolicyService._find_block_note_with_text(
                        policy.rules, fact.exact_string_match
                    )

                # Search in brand if not found yet
                if (
                    not block_note_id
                    and policy.brand
                    and section_name == "brand"
                ):
                    block_note_id = PolicyService._find_block_note_with_text(
                        policy.brand, fact.exact_string_match
                    )

                if block_note_id:
                    # Create enhanced fact with block note ID
                    enhanced_fact = ContradictingFactBlockNote(
                        scenario_name=fact.scenario_name,
                        exact_string_match=fact.exact_string_match,
                        block_note_id=block_note_id,
                    )
                    enhanced_facts.append(enhanced_fact)
                else:
                    # If block note ID not found, create a version without ID
                    logger.warning(
                        f"Could not find block note ID for contradiction: {fact.exact_string_match} in scenario {fact.scenario_name}"
                    )
                    # Still add the fact even without block note ID to ensure we don't lose contradictions
                    enhanced_fact = ContradictingFactBlockNote(
                        scenario_name=fact.scenario_name,
                        exact_string_match=fact.exact_string_match,
                        block_note_id="",  # Empty string for missing block note ID
                    )
                    enhanced_facts.append(enhanced_fact)

            # Create enhanced contradiction response if we have any facts
            if enhanced_facts:
                enhanced_contradiction = BlockNoteContradictionResponse(
                    contradiction=contradiction.contradiction,
                    contradicting_facts=enhanced_facts,
                )
                enhanced_contradictions.append(enhanced_contradiction)

        return BlockNotePolicyContradiction(
            contradictions=enhanced_contradictions,
            confusion_rating=contradictions.confusion_rating,
            notes=contradictions.notes,
        )

    @staticmethod
    def _find_block_note_with_text(block_note: BlockNote, text: str) -> Optional[str]:
        """
        Find the ID of the block note that contains the given text.

        Args:
            block_note: The BlockNote to search in
            text: The text to search for

        Returns:
            The ID of the block note containing the text, or None if not found
        """
        from agent_policies.policy_models import BlockNoteMarkdown

        def normalize_text(t: str) -> str:
            """Normalize text for comparison by removing extra whitespace and converting to lowercase."""
            return " ".join(t.lower().split())

        def search_blocks(blocks):
            for block in blocks:
                # Check if text is in this block's content
                content_text = ""
                if isinstance(block.content, str):
                    content_text = block.content
                elif isinstance(block.content, list):
                    for item in block.content:
                        if isinstance(item, str):
                            content_text += item
                        elif isinstance(item, dict):
                            if "text" in item:
                                content_text += item["text"]
                            elif "content" in item:
                                # Handle nested content structures
                                if isinstance(item["content"], list):
                                    for nested_item in item["content"]:
                                        if (
                                            isinstance(nested_item, dict)
                                            and "text" in nested_item
                                        ):
                                            content_text += nested_item["text"]
                                        elif isinstance(nested_item, str):
                                            content_text += nested_item

                # Normalize both texts for comparison
                normalized_content = normalize_text(content_text)
                normalized_search = normalize_text(text)

                if normalized_search in normalized_content:
                    return block.id

                # Recursively search children blocks
                if block.children:
                    child_blocks = [
                        BlockNoteMarkdown(**child) for child in block.children
                    ]
                    child_id = search_blocks(child_blocks)
                    if child_id:
                        return child_id

            return None

        return search_blocks(block_note.blocks)

    @staticmethod
    def _get_unauthorized_references(
        block_note: BlockNote,
        approved_functions: List[str],
        approved_variables: List[str],
    ) -> List[BlockNoteContradictionResponse]:
        """Recursively scan a BlockNote for ACTION / MENTION references that are not in the approved lists.
        Returns a list of BlockNoteContradictionResponse; empty if no issues."""

        violations: List[BlockNoteContradictionResponse] = []

        def add_violation(
            name: str, display: str, is_function: bool, blk_id: str
        ) -> None:
            contradiction_msg = f"Unauthorized {'function' if is_function else 'variable'} reference: {name}"
            violations.append(
                BlockNoteContradictionResponse(
                    contradiction=contradiction_msg,
                    contradicting_facts=[
                        ContradictingFactBlockNote(
                            scenario_name=block_note.name,
                            exact_string_match=display,
                            block_note_id=blk_id,
                        )
                    ],
                )
            )

        def recurse(b: BlockNoteMarkdown) -> None:  # type: ignore[name-defined]
            # Recurse into children first to mirror find_block_id_by_text depth-first logic
            for child_dict in b.children or []:
                try:
                    child = (
                        child_dict
                        if isinstance(child_dict, BlockNoteMarkdown)
                        else BlockNoteMarkdown(**child_dict)
                    )
                except Exception:
                    continue
                recurse(child)

            # Check the current block itself
            if b.type == BlockNoteMarkdownType.ACTION:
                action_name = b.props.get("actionName", "")
                if action_name and action_name not in approved_functions:
                    add_violation(action_name, f"`{action_name}()`", True, b.id)
            elif b.type == BlockNoteMarkdownType.MENTION:
                var_name = b.props.get("mention", "")
                if var_name and var_name not in approved_variables:
                    add_violation(var_name, f"{{{var_name}}}", False, b.id)

            # Also inspect inline content items that may contain ACTION / MENTION dicts
            if isinstance(b.content, list):
                for item in b.content:
                    if not isinstance(item, dict):
                        continue
                    item_type = item.get("type")
                    if item_type == BlockNoteMarkdownType.ACTION:
                        a_name = item.get("props", {}).get("actionName", "")
                        if a_name and a_name not in approved_functions:
                            add_violation(a_name, f"`{a_name}()`", True, b.id)
                    elif item_type == BlockNoteMarkdownType.MENTION:
                        v_name = item.get("props", {}).get("mention", "")
                        if v_name and v_name not in approved_variables:
                            add_violation(v_name, f"{{{v_name}}}", False, b.id)

        for top in block_note.blocks:
            recurse(top)

        return violations

    @staticmethod
    def _get_block_note_map(policy: AgentPolicyType) -> Dict[str, BlockNote]:
        """Return a mapping key->BlockNote for all block-notes in the policy.
        The key format is stable so we can diff two policies.
        """
        mapping: Dict[str, BlockNote] = {}

        # Single-value sections
        if policy.overrides:
            mapping["overrides"] = policy.overrides
        if policy.rules:
            mapping["rules"] = policy.rules
        if policy.brand:
            mapping["brand"] = policy.brand

        # List sections – prepend section type to make keys unique even if names repeat
        for scenario in policy.scenarios:
            mapping[f"scenario:{scenario.name}"] = scenario
        for doc in policy.supporting_docs:
            mapping[f"supporting_docs:{doc.name}"] = doc

        return mapping

    @staticmethod
    def _compute_block_level_diff(
        old_policy: Optional[AgentPolicyType], new_policy: AgentPolicyType
    ) -> List["BlockChange"]:
        """Compute granular diff between two policies at the BlockNote level.

        Returns a list of BlockChange objects describing additions, removals or modifications.
        If old_policy is None, treat everything as added.
        """
        changes: List[BlockChange] = []

        if old_policy is None:
            # Everything is new – treat each block as an addition
            for key, blk in PolicyService._get_block_note_map(new_policy).items():
                changes.append(
                    BlockChange(
                        block_id=key,
                        section_name=key.split(":", 1)[0],
                        old_markdown=None,
                        new_markdown=blk.markdown,
                    )
                )
            return changes

        old_map = PolicyService._get_block_note_map(old_policy)
        new_map = PolicyService._get_block_note_map(new_policy)

        # Keys union
        all_keys = set(old_map) | set(new_map)

        for key in all_keys:
            old_blk = old_map.get(key)
            new_blk = new_map.get(key)

            if old_blk and not new_blk:
                # Removed
                changes.append(
                    BlockChange(
                        block_id=key,
                        section_name=key.split(":", 1)[0],
                        old_markdown=old_blk.markdown,
                        new_markdown=None,
                    )
                )
            elif new_blk and not old_blk:
                # Added
                changes.append(
                    BlockChange(
                        block_id=key,
                        section_name=key.split(":", 1)[0],
                        old_markdown=None,
                        new_markdown=new_blk.markdown,
                    )
                )
            else:
                # Both exist – compare markdown strings
                if old_blk.markdown != new_blk.markdown:
                    changes.append(
                        BlockChange(
                            block_id=key,
                            section_name=key.split(":", 1)[0],
                            old_markdown=old_blk.markdown,
                            new_markdown=new_blk.markdown,
                        )
                    )
        return changes

    @staticmethod
    def _is_minor_change(changes: List["BlockChange"]) -> bool:
        """Heuristic: a change is minor if it affects exactly one block and is small in size."""
        if len(changes) != 1:
            return False

        change = changes[0]

        if not change.old_markdown or not change.new_markdown:
            return False

        # Consider overrides & rules as critical – always major
        if change.section_name in {"overrides", "rules"}:
            return False

        diff = difflib.ndiff(change.old_markdown, change.new_markdown)
        num_diffs = sum(1 for d in diff if d.startswith("- ") or d.startswith("+ "))

        return num_diffs <= 700
