from django.core.validators import RegexValidator

from shared.utils.git_utils import GIT_NAME_REGEX

GIT_NAME_VALIDATOR = RegexValidator(
    regex=GIT_NAME_REGEX,
    message="git_name must be lowercase kebab-case (letters, numbers, hyphens).",
)
