from enum import StrEnum
from pydantic import BaseModel, Field
from typing import List, Dict

class ClassifierModel(StrEnum):
    GPT_4_1_MINI_PRIORITY = "gpt-4.1-mini-priority"
    GPT_4_1_PRIORITY = "gpt-4.1-priority"
    GPT_5_1_PRIORITY = "gpt-5.1-priority"
    GPT_5_2 = "gpt-5.2"
    GPT_5_2_PRIORITY = "gpt-5.2-priority"
    GEMINI_2_0_FLASH = "gemini-2.0-flash"
    CLAUDE_4_SONNET = "claude-4-sonnet"
    QWEN3_8B_SCENARIO_CLASSIFIER = "qwen3-8b-scenario-classifier"

# Classifier defaults - defined here to avoid circular imports with constants.py
DEFAULT_CLASSIFIER_PRIMARY_MODEL = ClassifierModel.GPT_4_1_MINI_PRIORITY
DEFAULT_CLASSIFIER_BACKUP_MODEL = ClassifierModel.GEMINI_2_0_FLASH
DEFAULT_CLASSIFIER_HEDGING_DELAY_MS = 400

class ContradictingFact(BaseModel):
    scenario_name: str = Field(description="The name of the scenario that contains the contradiction.")
    exact_string_match: str = Field(description="The exact string that is a contradiction.")
    block_note_id: str = Field(description = "ID of the block note which contains the text with the contradiction")

class ContradictionResponse(BaseModel):
    contradiction: str = Field(description="The contradiction found in the policies.")
    contradicting_facts: List[ContradictingFact] = Field(description="The facts that are contradicting each other.")

class PolicyContradiction(BaseModel):
    contradictions: List[ContradictionResponse] = Field(description="The contradictions found in the policies.")
    confusion_rating: int = Field(description="The rating of the confusion of the system prompt.")
    notes: str = Field(description="Succint notes about the contradictions and the confusion rating.")

class PolicyType(StrEnum):
    """Extensible policy section types for shared policies and SPC composition."""
    SCENARIO = "SCENARIO"

class EmbeddingModel(StrEnum):
    """Embedding models available"""
    OPENAI_LARGE = "text-embedding-3-large"
    OPENAI_SMALL = "text-embedding-3-small"
    VOYAGE_3 = "voyage/voyage-3"
    VOYAGE_3_LITE = "voyage/voyage-3-lite"
    VOYAGE_3_5_LITE = "voyage/voyage-3.5-lite"
    VOYAGE_3_5 = "voyage/voyage-3.5"
    EMBED_4 = "cohere/embed-v4.0"
    GEMINI_001 = "gemini/gemini-embedding-001"

class GeneralInformationDocument(BaseModel):
    title: str = Field(description="The title of the document")
    content: str = Field(description="The content of the document")
    embeddings: Dict[EmbeddingModel, List[float]] = Field(
        description="Dictionary mapping embedding models to their vectors",
        default_factory=dict
    )

class ScenarioSection(BaseModel):
    """Individual scenario with its prompt and tools for sectional prompts."""
    id: str = Field(description="Unique identifier for the scenario")
    name: str = Field(description="Human-readable scenario name")
    scenario_prompt: str = Field(description="Full scenario content to append when active")
    allowed_tools: List[str] = Field(default_factory=list, description="Tool names allowed for this scenario")
    summary: str = Field(default="", description="Brief actionable summary for base prompt")
    runtime_condition_expr: str = Field(
        default="",
        description="Deterministic runtime expression; scenario is eligible for new injection only when it evaluates true. Empty means always eligible.",
    )


class SystemPromptConfig(BaseModel):
    """Sectional system prompt configuration persisted on Agent.

    - base_prompt: Core prompt with overrides, rules, general info, supporting docs, and scenario summaries
    - always_on_tools: Non-scenario tools from base sections (excluding allowlist logic at runtime)
    - scenarios: List of scenario-specific sections and their allowed tools
    - classifier_*: Model configuration for scenario classification
    """
    enabled: bool = Field(default=True, description="Whether sectional prompt config is enabled at runtime")
    base_prompt: str = Field(description="Core prompt with overrides, rules, summaries")
    always_on_tools: List[str] = Field(default_factory=list, description="Non-scenario tools referenced in base sections")
    scenarios: List[ScenarioSection] = Field(default_factory=list, description="Scenario-specific sections")
    # Scenario classifier model configuration
    classifier_primary_model: str | None = Field(
        default=DEFAULT_CLASSIFIER_PRIMARY_MODEL,
        description="Primary model for scenario classification (e.g., 'qwen3-8b-scenario-classifier', 'gpt-4.1-mini-priority'). If None, uses default."
    )
    classifier_backup_model: str | None = Field(
        default=DEFAULT_CLASSIFIER_BACKUP_MODEL,
        description="Backup model for hedging (e.g., 'gemini-2.0-flash'). If None, uses default."
    )
    enable_classifier_hedging: bool = Field(default=True, description="Enable hedging strategy for scenario classification")
    classifier_hedging_delay_ms: int = Field(
        default=DEFAULT_CLASSIFIER_HEDGING_DELAY_MS,
        description="Delay in milliseconds before firing backup request"
    )


# Fields on SystemPromptConfig that are not derived from policy content and
# should be controlled by the main agents service (e.g., model selection for
# the scenario classifier). When jobs rebuilds sectional prompts, these
# keys should typically be preserved rather than overwritten.
NON_POLICY_SYSTEM_PROMPT_CONFIG_FIELDS: tuple[str, ...] = (
    "enabled",
    "classifier_primary_model",
    "classifier_backup_model",
    "enable_classifier_hedging",
    "classifier_hedging_delay_ms",
)
