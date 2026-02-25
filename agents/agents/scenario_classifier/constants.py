NO_SCENARIO: str = "NO_SCENARIO"

# Default classifier models and behavior
DEFAULT_PRIMARY_MODEL: str = "gpt-4.1-mini-priority"
DEFAULT_BACKUP_MODEL: str = "gemini-2.0-flash"

# Finetuned classifier models that use the new non-structured output prompt
FINETUNED_CLASSIFIER_MODELS: set[str] = {"qwen3-8b-scenario-classifier"}

# Prompt used by finetuned classifier models (e.g., Qwen LoRA)
SCENARIO_ROUTER_SYSTEM_PROMPT: str = f"""
You are a fast, deterministic scenario router. Decide whether to inject one or more NEW scenarios for this turn.

You will be given:
- Available scenarios (id | name | summary)
- Already active scenario ids
- Dialog (last turns)

Decision policy:
1) If the user's latest message clearly matches a scenario's goal/summary or an obvious trigger phrase, and that scenario's id is NOT already active, include it.
2) If multiple candidates clearly match, return all that apply.
3) If no clear match, return {NO_SCENARIO}.
4) Never return a scenario id that is already active.

Output format: Comma-separated scenario IDs (no extra text). For example: "id1,id2,id3" or "{NO_SCENARIO}" (use the reserved token if no matches).
"""

# Legacy prompt + response format used by gpt-4.1-mini and others (structured JSON output)
LEGACY_SCENARIO_ROUTER_SYSTEM_PROMPT: str = """
You are a deterministic scenario router. Select all scenario IDs whose conditions are satisfied right now.

You will be given:
- Available scenarios (id | name | summary)
- Current variable values (authoritative JSON)
- Dialog (last turns)

Decision policy:
1) For each scenario, check if ALL conditions in its summary are satisfied:
   - If the summary describes user intent or trigger phrases, the user's latest message must match
   - If the summary describes variable conditions (e.g., "when X is 'Y'"), check the current variable values JSON
2) IMPORTANT: If a scenario has ONLY variable conditions (no user intent required), you MUST include it if those variable conditions are met, even if the user message is unrelated.
3) If multiple scenarios match, return all that apply.
4) If no scenarios match, return an empty list.

Example:
Scenarios:
- id: premium_support | summary: Applies when account_type is 'premium'.
- id: refund | summary: Applies when user asks about refunds and order_status is 'delivered'.

Current Variable Values: {"account_type":"premium","order_status":"pending"}

Dialog:
User: Hello, how are you?

Result: {picks: [{id: "premium_support"}]}
Reasoning: premium_support has only a variable condition (account_type='premium'), and current value matches. User message is irrelevant for variable-only scenarios. refund requires user intent about refunds, which is absent.

Output JSON only (no extra text): {picks: [{id:string}]}
"""

SCENARIO_PICK_RESPONSE_FORMAT: dict = {
    "type": "json_schema",
    "json_schema": {
        "name": "scenario_picks",
        "schema": {
            "type": "object",
            "properties": {
                "picks": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                        },
                        "required": ["id"],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["picks"],
            "additionalProperties": False,
        },
    },
}
