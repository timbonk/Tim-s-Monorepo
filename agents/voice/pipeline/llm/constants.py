"""Constants for LLM message generation."""

from shared.enums import Models
from shared.enums.reasoning import ReasoningEffort
from shared.enums.verbosity import Verbosity
from shared.utils.reasoning_utils import apply_reasoning_effort_to_completion_params
from shared.utils.verbosity_utils import apply_verbosity_to_completion_params

# Pre-built completion params for lightweight message generation tasks
# (transfer, end call, SMS, welcome, voicemail, translation, etc.)

MSG_GEN_PARAMS = {
    "model": Models.GPT_5_2,
}
apply_reasoning_effort_to_completion_params(
    completion_params=MSG_GEN_PARAMS,
    reasoning_effort=ReasoningEffort.NONE,
    model=Models.GPT_5_2,
)
apply_verbosity_to_completion_params(
    completion_params=MSG_GEN_PARAMS,
    verbosity=Verbosity.LOW,
    model=Models.GPT_5_2,
)
