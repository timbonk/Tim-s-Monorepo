from shared.enums import Models


def test_models_includes_gpt_5_2() -> None:
    assert Models.GPT_5_2.value == "gpt-5.2"
    assert Models("gpt-5.2") == Models.GPT_5_2
    assert Models.GPT_5_2_PRIORITY.value == "gpt-5.2-priority"
    assert Models("gpt-5.2-priority") == Models.GPT_5_2_PRIORITY


def test_gpt_5_2_flags() -> None:
    assert Models.GPT_5_2.is_openai()
    assert Models.GPT_5_2.supports_reasoning
    assert Models.GPT_5_2_PRIORITY.is_openai()
    assert Models.GPT_5_2_PRIORITY.supports_reasoning
