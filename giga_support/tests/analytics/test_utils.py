from analytics.utils import clean_agent_config


def test_clean_agent_config_top_level_and_nested():
    # Arrange: config containing top-level and nested sensitive keys
    original = {
        "system_prompt": "secret",
        "voice_provider": "provider-x",
        "safe_key": "keep-me",
        "profile": {"voice_provider": "should-remove", "other": 1},
        "profiles": [
            {"voice_provider": "remove"},
            {"other": "keep"},
        ],
        "identity_config": {
            "identities": {"voice_settings": {"foo": "bar"}},
            "probabilities": {"a": 1},
            "strategy": "baz",
        },
    }

    # Act
    cleaned = clean_agent_config(original)

    # Assert: top-level keys removed
    assert "system_prompt" not in cleaned
    assert "voice_provider" not in cleaned

    # Assert: nested removals
    assert "profile" in cleaned
    assert "voice_provider" not in cleaned["profile"]  # removed from nested dict
    assert "profiles" in cleaned
    for item in cleaned["profiles"]:
        assert "voice_provider" not in item  # removed from list of dicts

    # identity_config nested path removals
    ident = cleaned.get("identity_config", {})
    assert "identities" in ident
    assert "voice_settings" not in ident.get("identities", {})
    assert "probabilities" not in ident
    assert "strategy" not in ident

    # Non-sensitive fields preserved
    assert cleaned.get("safe_key") == "keep-me"
