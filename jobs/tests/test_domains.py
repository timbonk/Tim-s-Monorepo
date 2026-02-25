"""Tests for Modal custom domain mapping helper."""

from unittest.mock import patch

import pytest

from utils.domains import get_jobs_domain_for_modal


class TestJobsModalDomainMapping:
    """Tests for jobs.utils.domains Modal-only helper."""

    def test_local_env_raises_for_modal_custom_domain(self):
        """Should fail fast when ENV=local is used with Modal custom_domains."""
        with patch.dict("os.environ", {"ENV": "local"}):
            with pytest.raises(ValueError, match="ENV=local is not valid"):
                get_jobs_domain_for_modal()

    def test_prod_env_returns_prod_domain(self):
        """Should return prod domain when ENV=prod."""
        with patch.dict("os.environ", {"ENV": "prod"}):
            assert get_jobs_domain_for_modal() == "jobs.gigaml.com"

    def test_default_env_returns_dev_domain(self):
        """Should default to dev domain when ENV is unset."""
        with patch.dict("os.environ", {}, clear=True):
            assert get_jobs_domain_for_modal() == "jobs.gigaml.net"
