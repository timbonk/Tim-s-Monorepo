"""Tests for service_urls module."""


from shared.utils.service_urls import (
    build_service_url,
    get_giga_support_domain,
    get_giga_support_url,
    get_jobs_domain,
    get_jobs_url,
)


# Test constants
JOBS_DOMAIN_LOCAL = "0.0.0.0:8081"
JOBS_DOMAIN_PROD = "jobs.gigaml.com"
JOBS_DOMAIN_DEV = "jobs.gigaml.net"

GS_DOMAIN_LOCAL = "localhost:8000"
GS_DOMAIN_PROD = "backend.gigaml.com"
GS_DOMAIN_DEV = "backend.gigaml.net"

JOBS_URL_LOCAL = f"http://{JOBS_DOMAIN_LOCAL}"
JOBS_URL_PROD = f"https://{JOBS_DOMAIN_PROD}"
JOBS_URL_DEV = f"https://{JOBS_DOMAIN_DEV}"

GS_URL_LOCAL = f"http://{GS_DOMAIN_LOCAL}"
GS_URL_PROD = f"https://{GS_DOMAIN_PROD}"
GS_URL_DEV = f"https://{GS_DOMAIN_DEV}"


class TestGetJobsDomain:
    """Test get_jobs_domain function."""
    
    def test_local_env(self):
        """Should return localhost with port for local environment."""
        assert get_jobs_domain("local") == JOBS_DOMAIN_LOCAL
    
    def test_prod_env(self):
        """Should return production domain for prod environment."""
        assert get_jobs_domain("prod") == JOBS_DOMAIN_PROD
    
    def test_dev_env(self):
        """Should return dev domain for dev environment."""
        assert get_jobs_domain("dev") == JOBS_DOMAIN_DEV
    
    def test_preview_env(self):
        """Should return dev domain for preview environment."""
        assert get_jobs_domain("preview") == JOBS_DOMAIN_DEV
    
    def test_default_env_dev(self):
        """Should default to dev when env arg is omitted."""
        assert get_jobs_domain() == JOBS_DOMAIN_DEV

    def test_empty_env_arg_defaults_safely(self):
        """Should treat empty env arg as unset and default safely."""
        assert get_jobs_domain("") == JOBS_DOMAIN_DEV

    def test_invalid_env_arg_defaults_to_dev(self):
        """Should safely fallback to dev for unsupported env values."""
        assert get_jobs_domain("staging") == JOBS_DOMAIN_DEV

class TestGetGigaSupportDomain:
    """Test get_giga_support_domain function."""
    
    def test_local_env(self):
        """Should return localhost with port for local environment."""
        assert get_giga_support_domain("local") == GS_DOMAIN_LOCAL
    
    def test_prod_env(self):
        """Should return production domain for prod environment."""
        assert get_giga_support_domain("prod") == GS_DOMAIN_PROD
    
    def test_dev_env(self):
        """Should return dev domain for dev environment."""
        assert get_giga_support_domain("dev") == GS_DOMAIN_DEV
    
    def test_preview_env(self):
        """Should return dev domain for preview environment."""
        assert get_giga_support_domain("preview") == GS_DOMAIN_DEV
    
    def test_default_env_dev(self):
        """Should default to dev when env arg is omitted."""
        assert get_giga_support_domain() == GS_DOMAIN_DEV

    def test_empty_env_arg_defaults_safely(self):
        """Should treat empty env arg as unset and default safely."""
        assert get_giga_support_domain("") == GS_DOMAIN_DEV

    def test_invalid_env_arg_defaults_to_dev(self):
        """Should safely fallback to dev for unsupported env values."""
        assert get_giga_support_domain("staging") == GS_DOMAIN_DEV

class TestBuildServiceUrl:
    """Test build_service_url function."""
    
    def test_localhost_uses_http(self):
        """Should use http:// for localhost domains."""
        assert build_service_url(GS_DOMAIN_LOCAL) == GS_URL_LOCAL
        assert build_service_url(GS_DOMAIN_LOCAL, use_https=True) == GS_URL_LOCAL
    
    def test_0_0_0_0_uses_http(self):
        """Should use http:// for 0.0.0.0 domains."""
        assert build_service_url(JOBS_DOMAIN_LOCAL) == JOBS_URL_LOCAL
        assert build_service_url(JOBS_DOMAIN_LOCAL, use_https=True) == JOBS_URL_LOCAL
    
    def test_production_domain_uses_https(self):
        """Should use https:// for production domains by default."""
        assert build_service_url(JOBS_DOMAIN_PROD) == JOBS_URL_PROD
        assert build_service_url(GS_DOMAIN_DEV) == GS_URL_DEV
    
    def test_use_https_false(self):
        """Should use http:// when use_https is False."""
        assert build_service_url(JOBS_DOMAIN_PROD, use_https=False) == f"http://{JOBS_DOMAIN_PROD}"


class TestGetJobsUrl:
    """Test get_jobs_url function."""
    
    def test_local_env(self):
        """Should return full URL with http for local."""
        assert get_jobs_url("local") == JOBS_URL_LOCAL
    
    def test_prod_env(self):
        """Should return full URL with https for prod."""
        assert get_jobs_url("prod") == JOBS_URL_PROD
    
    def test_dev_env(self):
        """Should return full URL with https for dev."""
        assert get_jobs_url("dev") == JOBS_URL_DEV
    
    def test_preview_env(self):
        """Should return full URL with https for preview."""
        assert get_jobs_url("preview") == JOBS_URL_DEV


class TestGetGigaSupportUrl:
    """Test get_giga_support_url function."""
    
    def test_local_env(self):
        """Should return full URL with http for local."""
        assert get_giga_support_url("local") == GS_URL_LOCAL
    
    def test_prod_env(self):
        """Should return full URL with https for prod."""
        assert get_giga_support_url("prod") == GS_URL_PROD
    
    def test_dev_env(self):
        """Should return full URL with https for dev."""
        assert get_giga_support_url("dev") == GS_URL_DEV
    
    def test_preview_env(self):
        """Should return full URL with https for preview."""
        assert get_giga_support_url("preview") == GS_URL_DEV
