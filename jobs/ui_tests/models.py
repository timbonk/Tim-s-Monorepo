from enum import StrEnum
from typing import Optional

from pydantic import BaseModel


class Test(BaseModel):
    name: str  # Derived from filename
    instructions: str  # Full markdown content

class TestResultState(StrEnum):
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"

class TestResult(BaseModel):
    test_name: str
    state: TestResultState
    message: str
    browser_base_sessionid: Optional[str] = None

class TestSuite(BaseModel):
    suite_id: str
    test_results: list[TestResult]

class RunTestsRequest(BaseModel):
    tests: list[Test]  # Client sends test definitions
    batch_size: int = 10  # Number of tests to run in parallel

class RunSuiteRequest(BaseModel):
    """Internal request passed to Modal function"""
    suite_id: str
    tests: list[Test]
    batch_size: int = 10

class RunTestsResponse(BaseModel):
    suite_id: str
    modal_function_id: str
    message: str

