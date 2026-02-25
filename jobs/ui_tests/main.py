import traceback

import modal

from logger import GlobalLogger
from ui_tests.models import RunSuiteRequest
from utils.conditional_modal import conditional_modal
from utils.modal_image import create_base_jobs_image

app = modal.App('ui-tests')

secrets = [
    modal.Secret.from_name("aws-env-secrets")
]

image = create_base_jobs_image(requirements_file="ui_tests/requirements.txt")


@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=3600  # 1 hour
)
async def run_suite(request: RunSuiteRequest):
    """Run a suite of tests in parallel batches"""
    try:
        from ui_tests.supabase_client import test_store
        from ui_tests.test_runner import TestRunner
        
        GlobalLogger.info(f"Running suite {request.suite_id} with {len(request.tests)} tests")
        
        # Create suite in Supabase with all tests in RUNNING state
        test_names = [test.name for test in request.tests]
        await test_store.create_suite(request.suite_id, test_names)
        
        # Create the test runner
        runner = TestRunner(
            tests=request.tests,
            suite_id=request.suite_id,
            batch_size=request.batch_size
        )
        
        # Run all tests and return results
        results = await runner.run_all()

        GlobalLogger.info(f"Suite {request.suite_id} completed: {len(results)} tests")
        return {"status": "success", "results": [r.model_dump() for r in results]}
    except Exception as e:
        error_msg = f"Error running suite {request.suite_id}: {str(e)}"
        GlobalLogger.error(f"{error_msg}\nTraceback: {traceback.format_exc()}")
        return {"status": "error", "message": error_msg}