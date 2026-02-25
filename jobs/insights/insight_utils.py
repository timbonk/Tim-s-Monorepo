import json


# Helper to pull system_prompt from stored agent_config
def _extract_system_prompt(agent_config_raw):
    if not agent_config_raw:
        return None
    if isinstance(agent_config_raw, dict):
        return agent_config_raw.get('system_prompt')
    # Some indices store it as a JSON string
    if isinstance(agent_config_raw, str):
        try:
            parsed = json.loads(agent_config_raw)
            if isinstance(parsed, dict):
                return parsed.get('system_prompt')
        except Exception:
            return None
    return None