"""Model identifiers for LLM configuration."""

from enum import StrEnum

class ModelProvider(StrEnum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GEMINI = "google"

class Models(StrEnum):
    """Valid model identifiers used across services."""
    # OpenAI models
    GPT_4O_MINI = "gpt-4o-mini"
    GPT_4O = "gpt-4o"
    OPENAI_REALTIME = "openai-realtime"
    GPT_5 = "gpt-5"
    GPT_5_MINI = "gpt-5-mini"
    GPT_5_NANO = "gpt-5-nano"
    GPT_5_1 = "gpt-5.1"
    GPT_5_1_PRIORITY = "gpt-5.1-priority"
    GPT_5_2 = "gpt-5.2"
    GPT_5_2_PRIORITY = "gpt-5.2-priority"
    GPT_4_1 = "gpt-4.1"
    GPT_4_1_MINI = "gpt-4.1-mini"
    GPT_4_1_NANO = "gpt-4.1-nano"
    GPT_4_1_PRIORITY = "gpt-4.1-priority"
    GPT_4_1_MINI_PRIORITY = "gpt-4.1-mini-priority"
    O1 = "o1"  # regular openai because we don't have azure deployment for it yet
    O3_MINI = "o3-mini"
    O4_MINI = "o4-mini"
    O3 = "o3"
    
    # Azure OpenAI models
    AZURE_GPT_4O = "azure/gpt-4o"
    AZURE_GPT_5 = "azure/gpt-5"
    AZURE_GPT_5_MINI = "azure/gpt-5-mini"
    AZURE_GPT_5_NANO = "azure/gpt-5-nano"
    AZURE_GPT_4_1 = "azure/gpt-4.1"
    AZURE_GPT_4_1_MINI = "azure/gpt-4.1-mini"
    AZURE_GPT_4_1_NANO = "azure/gpt-4.1-nano"
    
    # Anthropic models
    CLAUDE_3_5_SONNET = "claude-3-5-sonnet"
    CLAUDE_3_7_SONNET = "claude-3-7-sonnet"
    CLAUDE_4_OPUS = "claude-4-opus"
    CLAUDE_4_SONNET = "claude-4-sonnet"
    CLAUDE_4_5_SONNET = "claude-4-5-sonnet"
    CLAUDE_4_5_OPUS = "claude-4-5-opus"
    CLAUDE_4_5_HAIKU = "claude-4-5-haiku"
    CLAUDE_3_7_SONNET_BEDROCK = "bedrock/us.anthropic.claude-3-7-sonnet-20250219-v1:0"
    
    # Gemini models
    GEMINI_2_0_FLASH = "gemini-2.0-flash"
    GEMINI_2_5_PRO = "gemini-2.5-pro"
    GEMINI_2_5_PRO_03_25 = "gemini-2.5-pro-preview-03-25"
    GEMINI_2_5_PRO_05_06 = "gemini-2.5-pro-preview-05-06"
    GEMINI_2_5_FLASH = "gemini-2.5-flash"

    @property
    def supports_reasoning(self) -> bool:
        """Check if this model supports reasoning capabilities."""
        return self in [
            Models.O3_MINI,
            Models.O4_MINI,
            Models.O3,
            Models.GPT_5,
            Models.GPT_5_MINI,
            Models.GPT_5_NANO,
            Models.GPT_5_1,
            Models.GPT_5_1_PRIORITY,
            Models.GPT_5_2,
            Models.GPT_5_2_PRIORITY,
            Models.GEMINI_2_5_PRO,
            Models.GEMINI_2_5_FLASH,
            Models.AZURE_GPT_5,
            Models.CLAUDE_3_7_SONNET,
            Models.CLAUDE_3_7_SONNET_BEDROCK,
            Models.CLAUDE_4_SONNET,
            Models.CLAUDE_4_OPUS,
            Models.CLAUDE_4_5_SONNET,
            Models.CLAUDE_4_5_OPUS,
        ]

    @property
    def supports_verbosity(self) -> bool:
        """Check if this model supports verbosity parameter.
        
        Verbosity controls output length/detail for GPT-5 family models.
        Currently supported by OpenAI GPT-5 and Azure GPT-5 variants.
        """
        return self in [
            # OpenAI GPT-5 family
            Models.GPT_5,
            Models.GPT_5_MINI,
            Models.GPT_5_NANO,
            Models.GPT_5_1,
            Models.GPT_5_1_PRIORITY,
            Models.GPT_5_2,
            Models.GPT_5_2_PRIORITY,
            # Azure GPT-5 variants
            Models.AZURE_GPT_5,
            Models.AZURE_GPT_5_MINI,
            Models.AZURE_GPT_5_NANO,
        ]

    def is_anthropic(self) -> bool:
        """Check if this is an Anthropic model."""
        return self in [
            Models.CLAUDE_3_5_SONNET,
            Models.CLAUDE_3_7_SONNET,
            Models.CLAUDE_4_OPUS,
            Models.CLAUDE_4_SONNET,
            Models.CLAUDE_4_5_SONNET,
            Models.CLAUDE_4_5_OPUS,
            Models.CLAUDE_4_5_HAIKU,
            Models.CLAUDE_3_7_SONNET_BEDROCK,
        ]

    def is_openai(self) -> bool:
        """Check if this is an OpenAI model."""
        return self in [
            Models.GPT_4O,
            Models.GPT_4O_MINI,
            Models.OPENAI_REALTIME,
            Models.O1,
            Models.GPT_4_1,
            Models.GPT_4_1_MINI,
            Models.GPT_4_1_NANO,
            Models.GPT_4_1_PRIORITY,
            Models.GPT_4_1_MINI_PRIORITY,
            Models.GPT_5,
            Models.GPT_5_MINI,
            Models.GPT_5_NANO,
            Models.GPT_5_1,
            Models.GPT_5_1_PRIORITY,
            Models.GPT_5_2,
            Models.GPT_5_2_PRIORITY,
            Models.O3,
            Models.O3_MINI,
            Models.O4_MINI,
            Models.AZURE_GPT_4O,
            Models.AZURE_GPT_5,
            Models.AZURE_GPT_5_MINI,
            Models.AZURE_GPT_5_NANO,
            Models.AZURE_GPT_4_1,
            Models.AZURE_GPT_4_1_MINI,
            Models.AZURE_GPT_4_1_NANO,
        ]

    def is_gemini(self) -> bool:
        """Check if this is a Gemini model."""
        return self in [
            Models.GEMINI_2_0_FLASH,
            Models.GEMINI_2_5_PRO,
            Models.GEMINI_2_5_PRO_03_25,
            Models.GEMINI_2_5_PRO_05_06,
            Models.GEMINI_2_5_FLASH,
        ]

    def provider(self) -> ModelProvider:
        """Get the provider name for this model."""
        if self.is_anthropic():
            return ModelProvider.ANTHROPIC
        elif self.is_openai():
            return ModelProvider.OPENAI
        elif self.is_gemini():
            return ModelProvider.GEMINI
        else:
            raise ValueError(f"Unknown model: {self}")

    def should_enable_prompt_caching(self) -> bool:
        """Check if prompt caching should be enabled for this model."""
        # Anthropic by default for certain models, so use prompt caching
        if self in [
            Models.CLAUDE_3_7_SONNET,
            Models.CLAUDE_4_OPUS,
            Models.CLAUDE_4_SONNET,
            Models.CLAUDE_4_5_SONNET,
            Models.CLAUDE_4_5_OPUS,
            Models.CLAUDE_4_5_HAIKU,
        ]:
            return True
        return False

    def get_litellm_model_name(self) -> str:
        """Get the LiteLLM model name with provider prefix."""
        # Return Azure and Bedrock models as-is
        if self.value.startswith("azure/") or self.value.startswith("bedrock/"):
            return self.value
        
        if self.is_anthropic():
            return f"anthropic/{self.value}-latest"
        elif self.is_openai():
            return f"openai/{self.value}"
        elif self.is_gemini():
            return f"gemini/{self.value}"
        else:
            return self.value
