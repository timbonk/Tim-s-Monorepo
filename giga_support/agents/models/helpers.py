import uuid
from datetime import datetime

from constants import (
    AGENT_TRANSFERABLE_TO_RELATIONSHIP_ID_PREFIX,
    MOBILE_NUMBER_ID_PREFIX,
    AGENT_ID_PREFIX,
    AGENT_TEMPLATE_ID_PREFIX,
    EXPERIMENT_ID_PREFIX,
    TEST_SUITE_RUN_ID_PREFIX,
    CHANGE_LOG_ID_PREFIX,
    SYSTEM_PROMPT_BUILD_LOG_ID_PREFIX,
)
from agents.policy.policy_defaults.scenario import DEFAULT_SCENARIO
from agents.policy.policy_defaults.supporting_docs_document import (
    DEFAULT_SUPPORTING_DOCS_DOCUMENT,
)
from agents.policy.policy_defaults.rules import DEFAULT_RULES
from agents.policy.policy_defaults.brand import DEFAULT_BRAND
from agents.policy.policy_defaults.overrides import DEFAULT_OVERRIDES
from agents.types import TranscriptionConfig, TranscriptionService


def get_default_mobile_number_id():
    return f"{MOBILE_NUMBER_ID_PREFIX}{uuid.uuid4()}"


def get_agent_id():
    return f"{AGENT_ID_PREFIX}{uuid.uuid4()}"


def get_test_suite_run_id():
    return f"{TEST_SUITE_RUN_ID_PREFIX}{uuid.uuid4()}"


def get_change_log_id():
    return f"{CHANGE_LOG_ID_PREFIX}{uuid.uuid4()}"


def get_agent_template_id():
    return f"{AGENT_TEMPLATE_ID_PREFIX}{uuid.uuid4()}"


def get_agent_transferable_to_relationship_id():
    return f"{AGENT_TRANSFERABLE_TO_RELATIONSHIP_ID_PREFIX}{uuid.uuid4()}"


def get_default_scenarios():
    return [DEFAULT_SCENARIO.model_dump()]


def get_default_supporting_docs():
    """Canonical default for supporting_docs field."""
    return [DEFAULT_SUPPORTING_DOCS_DOCUMENT.model_dump()]


def get_default_rules():
    return DEFAULT_RULES.model_dump()


def get_default_brand():
    """Canonical default for brand field."""
    return DEFAULT_BRAND.model_dump()


# ===== Migration compatibility wrappers =====
# Keep these so historical migrations continue to run.

def get_default_general_information():
    """Deprecated: Use get_default_supporting_docs(). Kept for migration compatibility."""
    return get_default_supporting_docs()


def get_default_general():
    """Deprecated: Kept for migration compatibility. Returns empty dict."""
    return {}


def get_default_messaging():
    """Deprecated: Use get_default_brand(). Kept for migration compatibility."""
    return get_default_brand()


def get_default_overrides():
    return DEFAULT_OVERRIDES.model_dump()


def default_transcription_config():
    return TranscriptionConfig(
        service=TranscriptionService.DEEPGRAM,
        prompt=None,
    ).model_dump()


def get_experiment_id():
    return f"{EXPERIMENT_ID_PREFIX}{uuid.uuid4()}"


def get_utc_now():
    """Return current UTC timestamp for mobile number assignment tracking."""
    from datetime import timezone as dt_timezone

    return datetime.now(dt_timezone.utc)


def get_system_prompt_build_log_id() -> str:

    return f"{SYSTEM_PROMPT_BUILD_LOG_ID_PREFIX}{uuid.uuid4()}"


