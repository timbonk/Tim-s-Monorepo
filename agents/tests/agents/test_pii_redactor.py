"""Tests for PIIRedactor."""

import pytest

from agents.base.services.pii_redactor import PIIRedactor


@pytest.mark.integration
@pytest.mark.asyncio
async def test_redact_text():
    """PIIRedactor.redact_text should redact PII from text."""
    redactor = PIIRedactor()
    try:
        result = await redactor.redact_text("My SSN is 859-98-0987")
        assert "859-98-0987" not in result
    finally:
        await redactor.close()

