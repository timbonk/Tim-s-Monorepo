import pytest

from agents.models import SharedCodeKind


class TestSharedCodeKindStrEnum:
    """
    Tests verifying that SharedCodeKind (a StrEnum) supports direct string membership checks.

    This behavior is important because we use `value in SharedCodeKind` instead of
    `value in [k.value for k in SharedCodeKind]` for validation. StrEnum supports this,
    but regular str+Enum does not.
    """

    def test_string_value_membership_post_conversation(self):
        """String value 'post_conversation' should be found in SharedCodeKind."""
        assert 'post_conversation' in SharedCodeKind

    def test_string_value_membership_executable_block(self):
        """String value 'executable_block' should be found in SharedCodeKind."""
        assert 'executable_block' in SharedCodeKind

    def test_invalid_string_not_in_enum(self):
        """Invalid string values should not be found in SharedCodeKind."""
        assert 'invalid_kind' not in SharedCodeKind
        assert '' not in SharedCodeKind
        assert 'POST_CONVERSATION' not in SharedCodeKind  # uppercase != value

    def test_enum_member_membership(self):
        """Enum members should also be found in SharedCodeKind."""
        assert SharedCodeKind.POST_CONVERSATION in SharedCodeKind
        assert SharedCodeKind.EXECUTABLE_BLOCK in SharedCodeKind

    def test_string_equality_with_enum_member(self):
        """String values should compare equal to their StrEnum members."""
        assert 'post_conversation' == SharedCodeKind.POST_CONVERSATION
        assert 'executable_block' == SharedCodeKind.EXECUTABLE_BLOCK
