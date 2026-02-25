import traceback
from logging import getLogger
from typing import List, Set

from shared.enums import Models, ReasoningEffort
from shared.schemas.model_config import ModelConfig

from clients.giga_support import giga_support_client
from litmus.litmus_models import RunTestsRequest, TestResult
from litmus.llm_as_judge.config import LLMAsJudgeConfig
from litmus.llm_as_judge.main import LLMAsJudge

logger = getLogger(__name__)

#test case implementation

class LitmusService:
    @classmethod
    async def run(cls, request: RunTestsRequest):
        judge_config = LLMAsJudgeConfig(
            judge_model = ModelConfig(model=Models.CLAUDE_4_5_OPUS, reasoning_effort=ReasoningEffort.HIGH),
            simulator_model = ModelConfig(model=Models.GPT_5_1, reasoning_effort=ReasoningEffort.MINIMAL),
            validate_sources = False,
            include_more_detail = False,
            batch_size = 25,
            max_retries = 3,
            test_cases = request.test_cases
        )

        llm_as_judge = LLMAsJudge(
            config = judge_config,
            agent_config = request.agent_config,
        )

        # Stream results as they complete and post incrementally to giga_support
        posted_ids: Set[str] = set()

        async def _post_single_result(result: TestResult):
            try:
                await giga_support_client.update_test_results(
                    agent_template_id=request.agent_template_id,
                    agent_id=request.agent_id,
                    test_results=[result.model_dump(mode = "json")],
                    test_suite_run_id=request.test_suite_run_id,
                )
                logger.info(
                    f"Posted incremental test result {result.id} for agent template {request.agent_template_id}"
                )
                if result.id:
                    posted_ids.add(result.id)
            except Exception as e:
                logger.error(
                    f"Failed posting incremental test result {result.id}: {str(e)}, traceback: {traceback.format_exc()}"
                )
                # Do not raise here to avoid aborting the remaining runs

        # Run tests with streaming callback
        try:
            all_results: List[TestResult] = await llm_as_judge.run_streaming(on_test_result=_post_single_result)
        except Exception as e:
            logger.error(f"LLMAsJudge streaming run failed: {str(e)}, traceback: {traceback.format_exc()}")
            raise e

        # Optionally send any results that might have failed to post during streaming
        remaining = [r for r in all_results if r.id not in posted_ids]
        if remaining:
            try:
                await giga_support_client.update_test_results(
                    agent_template_id=request.agent_template_id,
                    agent_id=request.agent_id,
                    test_results=[r.model_dump(mode = "json") for r in remaining],
                    test_suite_run_id=request.test_suite_run_id,
                )
                logger.info(
                    f"Posted {len(remaining)} remaining test results for agent template {request.agent_template_id}"
                )
            except Exception as e:
                logger.error(
                    f"Failed to post remaining test results: {str(e)}, traceback: {traceback.format_exc()}"
                )

        return all_results
