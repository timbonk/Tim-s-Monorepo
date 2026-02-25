from typing import TypedDict

from pydantic import BaseModel, Field


class ScenarioSection(BaseModel):
    id: str = Field(description="Unique identifier for the scenario")
    name: str = Field(description="Human-readable scenario name")
    scenario_prompt: str = Field(default="", description="Full scenario content to append when active")
    allowed_tools: list[str] = Field(default_factory=list, description="Tool names allowed for this scenario")
    summary: str = Field(default="", description="Brief actionable summary for base prompt")
    runtime_condition_expr: str = Field(
        default="",
        description="Deterministic runtime expression gate. Empty means always eligible for new injection.",
    )

class SystemPromptConfig(BaseModel):
    enabled: bool = Field(default=True, description="Whether sectional prompt config is enabled at runtime")
    base_prompt: str = Field(description="Core prompt with overrides, rules, summaries")
    always_on_tools: list[str] = Field(default_factory=list, description="Non-scenario tools referenced in base sections")
    scenarios: list[ScenarioSection] = Field(default_factory=list, description="Scenario-specific sections")
    # Scenario classifier model configuration
    classifier_primary_model: str | None = Field(default=None, description="Primary model for scenario classification (e.g., 'qwen3-8b-scenario-classifier', 'gpt-4.1-mini-priority'). If None, uses default.")
    classifier_backup_model: str | None = Field(default=None, description="Backup model for hedging (e.g., 'gemini-2.0-flash'). If None, uses default.")
    enable_classifier_hedging: bool = Field(default=True, description="Enable hedging strategy for scenario classification")
    classifier_hedging_delay_ms: int = Field(default=400, description="Delay in milliseconds before firing backup request")

class ScenarioDecision(TypedDict):
    active_scenarios: set[str]
    inject_ids: list[str]

class ScenarioPick(BaseModel):
    id: str

class ScenarioPicks(BaseModel):
    picks: list[ScenarioPick] = Field(default_factory=list)
