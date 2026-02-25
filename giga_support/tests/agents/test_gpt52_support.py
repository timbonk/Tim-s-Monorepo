from agents.types.base_types import LLM, VoiceLLMOptions
from enums import LLM as LiteLLM


def test_gpt_5_2_is_available_in_agents_enums() -> None:
    assert LLM.GPT_5_2.value == "gpt-5.2"
    assert VoiceLLMOptions.GPT_5_2.value == "gpt-5.2"
    assert LLM.GPT_5_2_PRIORITY.value == "gpt-5.2-priority"
    assert VoiceLLMOptions.GPT_5_2_PRIORITY.value == "gpt-5.2-priority"


def test_gpt_5_2_is_available_in_litellm_constants() -> None:
    assert LiteLLM.GPT_5_2.value == "gpt-5.2"
