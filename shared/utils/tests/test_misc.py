"""
Tests for utils/misc.py
"""


import pytest

from shared.utils.misc import is_subset, validate_phone_number


@pytest.mark.parametrize(
    "sub,sup,expected",
    [
        ({"a": 1}, {"a": 1}, True),  # identical
        ({"a": 1}, {"a": 1, "b": 2}, True),  # sup has extra field
        ({"a": 1}, {"b": 2}, False),  # missing key
        (
            {"a": {"b": 2}},
            {"a": {"b": 2, "c": 3}},
            True,
        ),  # nested subset with extra keys in sup
        (
            {"a": {"b": 2}},
            {"a": {"b": 3}},
            False,
        ),  # nested value mismatch
        (
            {"a": {"b": {"c": 1}}},
            {"a": {"b": {"c": 1, "d": 2}, "e": 5}, "f": 6},
            True,
        ),  # deep nested subset
    ],
)
def test_is_subset(sub, sup, expected):
    assert is_subset(sub, sup) is expected


@pytest.mark.parametrize(
    "phone,expected",
    [
        # Valid phone numbers
        ("+14155551234", "+14155551234"),  # Clean E.164
        ("+1 (415) 555-1234", "+14155551234"),  # Formatted with spaces/parens/dashes
        ("+44 20 7946 0958", "+442079460958"),  # UK number with spaces
        ("+12345678", "+12345678"),  # Minimum length (8 digits)
        ("+123456789012345", "+123456789012345"),  # Maximum length (15 digits)
        # SIP URIs pass through unchanged
        ("sip:user@domain.com", "sip:user@domain.com"),
        ("sip:+14155551234@gateway.com", "sip:+14155551234@gateway.com"),
        # Invalid - no + prefix
        ("14155551234", None),
        ("1-415-555-1234", None),
        # Invalid - too short (less than 8 digits)
        ("+1234567", None),
        ("+1234", None),
        # Invalid - too long (more than 15 digits)
        ("+1234567890123456", None),
        # Letters are stripped, digits kept (matches serializer behavior)
        ("+1415abc1234", "+14151234"),  # Letters stripped, 8 digits remain = valid
        ("+1415CALL123", None),  # Letters stripped, 7 digits remain = invalid (too short)
        # Empty/None
        ("", None),
        (None, None),
    ],
)
def test_validate_phone_number(phone, expected):
    assert validate_phone_number(phone) == expected
