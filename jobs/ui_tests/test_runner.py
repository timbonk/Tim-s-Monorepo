import asyncio
import os
import traceback

from pydantic import BaseModel
from shared.utils.vault import get_secret
from stagehand import Stagehand, StagehandConfig

from logger import GlobalLogger
from ui_tests.models import Test, TestResult, TestResultState
from ui_tests.supabase_client import test_store

os.environ["GEMINI_API_KEY"] = get_secret("GEMINI_API_KEY")
os.environ["BROWSERBASE_API_KEY"] = get_secret("BROWSERBASE_API_KEY")
os.environ["BROWSERBASE_PROJECT_ID"] = get_secret("BROWSERBASE_PROJECT_ID")
os.environ["BROWSERBASE_CONTEXT_ID"] = get_secret("BROWSERBASE_CONTEXT_ID")

class TestRunner:
    """Runs UI tests in parallel batches using Stagehand"""
    
    def __init__(self, tests: list[Test], suite_id: str, batch_size: int = 10):
        self.tests = tests
        self.suite_id = suite_id
        self.batch_size = batch_size
    
    async def run_single_test(self, test: Test) -> TestResult:
        """Execute a single test using Stagehand browser automation"""
        stagehand = None
        try:
            GlobalLogger.info(f"Running test: {test.name}")
            
            # Create fresh Stagehand config for this test
            config = StagehandConfig(
                env="BROWSERBASE",
                api_key=os.getenv("BROWSERBASE_API_KEY"),
                project_id=os.getenv("BROWSERBASE_PROJECT_ID"),
                headless=True,
                dom_settle_timeout_ms=3000,
                browserbase_session_create_params={
                    "browser_settings": {
                        "context": {
                            "id": os.getenv("BROWSERBASE_CONTEXT_ID"),
                            "persist": True
                        },
                        "viewport": {
                            "width": 1288,
                            "height": 711
                        }
                    },
                    "user_metadata": {
                        "test_name": test.name,
                        "suite_id": self.suite_id
                    }
                },
                model_name="google/gemini-2.0-flash",
                model_client_options={"apiKey": os.getenv("GEMINI_API_KEY")},
                use_api=False
            )
            
            # Initialize Stagehand
            stagehand = Stagehand(config)
            await stagehand.init()
            await test_store.update_test_result(self.suite_id, TestResult(
                test_name=test.name,
                state=TestResultState.RUNNING,
                message="Browser base session initialized",
                browser_base_sessionid=stagehand.session_id
            ))

            # Navigate to the base page
            await stagehand.page.goto("https://console.gigaml.net/")

            class Answer(BaseModel):
                is_login_page: bool

            answer = await stagehand.page.extract("is this a login page?", schema=Answer)

            if answer.is_login_page:
                GlobalLogger.info(f"Test {test.name} FAILED: set up auth for the test before running it")
                return TestResult(
                    test_name=test.name,
                    state=TestResultState.FAILED,
                    message="Test failed - set up auth for the test before running it",
                    browser_base_sessionid=stagehand.session_id
                )
            
            # Create agent
            agent = stagehand.agent(
                model="gemini-2.5-computer-use-preview-10-2025",
                instructions=(
                    "You are a helpful web navigation assistant that helps test user interfaces. "
                    "You are currently on the following page: https://console.gigaml.net/. "
                    "Do not ask follow up questions, use your best judgement."
                    "You should not type new urls."
                ),
                options={"apiKey": os.getenv("GEMINI_API_KEY")}
            )

            # Add marker instruction
            marker_instruction = (
                "Your last message should be a summary of the steps you took to complete the test."
                "You should explain thoroughy what you did to complete the test and what went wrong if it failed."
                "At the very end of your final message, write exactly one of these tokens on its own line: "
                "test_passed or test_failed. Do not include anything after that token."
            )
            
            # Execute test with full markdown instructions
            instruction = f"{test.instructions}\n\n{marker_instruction}"
            result = await agent.execute(instruction=instruction, max_steps=40)
            
            # Parse result
            result_message = result.message.lower()
            
            if "test_passed" in result_message:
                GlobalLogger.info(f"Test {test.name} PASSED")
                return TestResult(
                    test_name=test.name,
                    state=TestResultState.PASSED,
                    message=result.message,
                    browser_base_sessionid=stagehand.session_id if stagehand else None
                )

            GlobalLogger.info(f"Test {test.name} FAILED")
            return TestResult(
                test_name=test.name,
                state=TestResultState.FAILED,
                message=result.message,
                browser_base_sessionid=stagehand.session_id if stagehand else None
            )
                
        except Exception as e:
            error_msg = f"Error running test {test.name}: {str(e)}"
            GlobalLogger.error(f"{error_msg}, traceback: {traceback.format_exc()}")
            return TestResult(
                test_name=test.name,
                state=TestResultState.FAILED,
                message=f"Test execution error: {str(e)}",
                browser_base_sessionid=stagehand.session_id if stagehand else None
            )
        finally:
            # Always clean up Stagehand
            if stagehand:
                try:
                    await stagehand.close()
                except Exception as e:
                    GlobalLogger.error(f"Error closing Stagehand: {str(e)}")
    
    async def run_all(self) -> list[TestResult]:
        """Run tests in batches and save results as they complete"""
        # Split tests into chunks based on batch_size
        chunks = [
            self.tests[i:i + self.batch_size]
            for i in range(0, len(self.tests), self.batch_size)
        ]
        
        GlobalLogger.info(f"Running {len(chunks)} batches of up to {self.batch_size} tests")
        
        all_results: list[TestResult] = []
        
        for _, chunk in enumerate(chunks, 1):       
            tasks = [
                asyncio.create_task(self.run_single_test(test)) 
                for test in chunk
            ]
            for completed in asyncio.as_completed(tasks):
                test_result: TestResult = await completed
                all_results.append(test_result)
                # Update in Supabase
                await test_store.update_test_result(self.suite_id, test_result)
                GlobalLogger.info(f"Test {test_result.test_name} completed with state: {test_result.state}")           

        GlobalLogger.info(f"All {len(all_results)} tests completed")
        return all_results
