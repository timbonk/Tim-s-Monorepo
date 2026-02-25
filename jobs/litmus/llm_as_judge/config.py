from pydantic import BaseModel, ConfigDict, Field
from shared.enums import Models, ReasoningEffort
from shared.schemas.model_config import ModelConfig

from litmus.litmus_models import TestCase, TestType


class LLMAsJudgeConfig(BaseModel):
    """Configuration specific to LLM-based tests
    validate_sources: This parameter is specific to RAG type systems. You can specify `sources` your LLM used to generate its response in the test case and this will check whether the incorrect response was due to lack of sources or something else.
    """
    judge_model: ModelConfig = Field(default_factory=lambda: ModelConfig(model=Models.O3, reasoning_effort=ReasoningEffort.HIGH))
    simulator_model: ModelConfig = Field(default_factory=lambda: ModelConfig(model=Models.GPT_5_MINI, reasoning_effort=ReasoningEffort.MINIMAL))
    validate_sources: bool = Field(default=False)
    include_more_detail: bool = Field(default=False)
    batch_size: int = Field(default=10)
    max_retries: int = Field(default=3)
    test_type: TestType = Field(default=TestType.LLM_AS_JUDGE)
    test_cases: list[TestCase] = Field(default_factory=list)
    
    # Modern Pydantic v2 configuration
    model_config = ConfigDict(
        arbitrary_types_allowed=True,
    )
    
    # For backward compatibility with the inheritance approach
    def __init__(self, **data):
        super().__init__(**data)