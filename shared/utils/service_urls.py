"""Service URL utilities for jobs and giga_support services.

This module provides centralized domain and URL resolution based on environment.
Used by git-sync to populate customer repo config files and by Modal deployments.
"""

from typing import Optional

# Environment constants
ENV_LOCAL = "local"
ENV_DEV = "dev"
ENV_PREVIEW = "preview"
ENV_PROD = "prod"
DEFAULT_ENV = ENV_DEV


def _resolve_env(env: Optional[str]) -> str:
    """Resolve environment name with safe fallback to default."""
    if not env:
        return DEFAULT_ENV

    if env in {ENV_LOCAL, ENV_DEV, ENV_PREVIEW, ENV_PROD}:
        return env

    return DEFAULT_ENV


def get_jobs_domain(env: Optional[str] = None) -> str:
    """Returns jobs service domain (with port if local) based on ENV.
    
    Args:
        env: Environment name (local/dev/preview/prod).
            If missing/empty/unsupported, defaults to dev.
        
    Returns:
        Domain with port if local (e.g., "0.0.0.0:8081" or "jobs.gigaml.com")
    """
    env = _resolve_env(env)
    if env == ENV_LOCAL:
        return "0.0.0.0:8081"
    elif env in [ENV_DEV, ENV_PREVIEW]:
        return "jobs.gigaml.net"
    else:  # prod
        return "jobs.gigaml.com"


def get_giga_support_domain(env: Optional[str] = None) -> str:
    """Returns giga_support (backend) service domain based on ENV.
    
    Args:
        env: Environment name (local/dev/preview/prod).
            If missing/empty/unsupported, defaults to dev.
        
    Returns:
        Domain with port if local (e.g., "localhost:8000" or "backend.gigaml.com")
    """
    env = _resolve_env(env)
    if env == ENV_LOCAL:
        return "localhost:8000"
    elif env in [ENV_DEV, ENV_PREVIEW]:
        return "backend.gigaml.net"
    else:  # prod
        return "backend.gigaml.com"


def build_service_url(domain: str, use_https: bool = True) -> str:
    """Build full service URL from domain.
    
    Args:
        domain: Domain with optional port (e.g., "jobs.gigaml.com" or "0.0.0.0:8081")
        use_https: Use https:// protocol. Automatically false for localhost/0.0.0.0
    
    Returns:
        Full URL with protocol (e.g., "https://jobs.gigaml.com" or "http://0.0.0.0:8081")
    """
    # Localhost and 0.0.0.0 always use http
    if domain.startswith("localhost") or domain.startswith("0.0.0.0"):
        return f"http://{domain}"
    
    protocol = "https" if use_https else "http"
    return f"{protocol}://{domain}"


def get_jobs_url(env: Optional[str] = None) -> str:
    """Returns full jobs service URL based on ENV.
    
    Args:
        env: Environment name (local/dev/preview/prod).
            If missing/empty/unsupported, defaults to dev.
        
    Returns:
        Full URL (e.g., "https://jobs.gigaml.com" or "http://0.0.0.0:8081")
    """
    return build_service_url(get_jobs_domain(env))


def get_giga_support_url(env: Optional[str] = None) -> str:
    """Returns full giga_support service URL based on ENV.

    Args:
        env: Environment name (local/dev/preview/prod).
            If missing/empty/unsupported, defaults to dev.

    Returns:
        Full URL (e.g., "https://backend.gigaml.com" or "http://localhost:8000")
    """
    return build_service_url(get_giga_support_domain(env))


# Auth domains and client IDs for PropelAuth OAuth.
# Used by git-sync to write auth config into giga.config.json so the CLI
# can authenticate without hardcoded presets.

AUTH_DOMAINS: dict[str, str] = {
    ENV_LOCAL: "83908137.propelauthtest.com",
    ENV_DEV: "auth.gigaml.net",
    ENV_PREVIEW: "auth.gigaml.net",
    ENV_PROD: "auth.gigaml.com",
}

CLIENT_IDS: dict[str, str] = {
    ENV_LOCAL: "435c8c17e2ade6a2f7dac1a63fa3aaa8",
    ENV_DEV: "cc25cbc3355ad0fb25f87380d9bbdca3",
    ENV_PREVIEW: "cc25cbc3355ad0fb25f87380d9bbdca3",
    ENV_PROD: "162ab12857031879058106913d1f6ed8",
}


def get_auth_url(env: Optional[str] = None) -> str:
    """Returns full PropelAuth URL based on ENV."""
    env = _resolve_env(env)
    return f"https://{AUTH_DOMAINS[env]}"


def get_auth_client_id(env: Optional[str] = None) -> str:
    """Returns OAuth client ID based on ENV."""
    env = _resolve_env(env)
    return CLIENT_IDS[env]
