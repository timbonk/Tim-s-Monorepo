from decimal import Decimal

from shared.utils.agent_version import (
    decimal_to_integer_version,
    integer_to_decimal_version,
    normalize_agent_version_for_storage,
    to_legacy_es_agent_version,
    to_pg_agent_version,
)


def test_decimal_to_integer_version():
    assert decimal_to_integer_version(Decimal("1.0")) == 1
    assert decimal_to_integer_version(Decimal("1.5")) == 6
    assert decimal_to_integer_version(Decimal("2.0")) == 11
    assert decimal_to_integer_version(Decimal("0.0")) is None


def test_integer_to_decimal_version():
    assert integer_to_decimal_version(1) == 1.0
    assert integer_to_decimal_version(6) == 1.5
    assert integer_to_decimal_version(11) == 2.0
    assert integer_to_decimal_version(None) == 0.0


def test_normalize_agent_version_for_storage():
    assert normalize_agent_version_for_storage(None) == (0.0, None)
    assert normalize_agent_version_for_storage(11) == (2.0, 11)
    assert normalize_agent_version_for_storage(12.0) == (2.1, 12)
    assert normalize_agent_version_for_storage(1.5) == (1.5, 6)


def test_shortcuts_use_normalized_outputs():
    assert to_legacy_es_agent_version(12) == 2.1
    assert to_legacy_es_agent_version(1.2) == 1.2
    assert to_pg_agent_version(1.2) == 3
    assert to_pg_agent_version(None) is None
