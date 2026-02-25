"""
Unified secrets management for all services.

Uses gigaml_secrets.CachedSecretsManager to fetch secrets from AWS Secrets Manager
with local caching. Falls back to environment variables in local/preview environments.
"""

import asyncio
import os
from typing import Optional

from gigaml_secrets import CachedSecretsManager

from shared.enums import Service

_manager: Optional[CachedSecretsManager] = None


def _get_manager() -> CachedSecretsManager:
    """Get or create the singleton secrets manager."""
    global _manager
    if _manager is None:
        env = os.environ.get("ENV", "local")
        _manager = CachedSecretsManager(env, fallback_region="us-west-2")
    return _manager


def get_secret(secret_name: str) -> str:
    """
    Get a secret value by name.

    In local/preview environments, checks environment variables first.
    Otherwise fetches from AWS Secrets Manager (with caching).
    """
    env = os.getenv("ENV", "local")
    env_value = os.getenv(secret_name)
    if env in {"local", "preview"} and env_value is not None:
        return env_value
    
    return _get_manager().get_secret(secret_name)


async def get_secret_async(secret_name: str) -> str:
    """
    Get a secret value (async version).

    Runs the blocking secrets manager call in a thread pool to avoid blocking the event loop.
    """
    return await asyncio.to_thread(get_secret, secret_name)


def upload_secret(secret_name: str, secret_value: str) -> None:
    """Upload a secret to AWS Secrets Manager."""
    _get_manager().upload_secret(secret_name, secret_value)


def add_secrets_to_env(
    keys: list[str] | None = None,
    key_mappings: dict[str, str] | None = None,
) -> None:
    """
    Load secrets into environment variables.

    Args:
        keys: List of secret names where env var name matches secret name.
        key_mappings: Dict mapping env_var_name -> secret_name (for when they differ).

    Example:
        add_secrets_to_env(
            keys=['OPENAI_API_KEY', 'ANTHROPIC_API_KEY'],
            key_mappings={'ELEVEN_API_KEY': 'ELEVENLABS_API_KEY'},
        )
    """
    for key in keys or []:
        val = get_secret(key)
        if val:
            os.environ[key] = val

    for env_key, secret_key in (key_mappings or {}).items():
        val = get_secret(secret_key)
        if val:
            os.environ[env_key] = val


# Service-specific secret configurations
_SERVICE_SECRETS: dict[Service, tuple[list[str], dict[str, str]]] = {
    Service.AGENTS: (
        [
            'OPENAI_API_KEY', 'DEEPGRAM_API_KEY', 'ANTHROPIC_API_KEY', 'CARTESIA_API_KEY',
            'LIVEKIT_API_KEY', 'LIVEKIT_API_SECRET', 'LIVEKIT_URL', 'GEMINI_API_KEY',
            'VOYAGE_API_KEY', 'JOBS_URL', 'JOBS_API_TOKEN', 'GLADIA_API_KEY',
        ],
        {'ELEVEN_API_KEY': 'ELEVENLABS_API_KEY'},
    ),
    Service.GIGA_SUPPORT: (
        ['OPENAI_API_KEY', 'ANTHROPIC_API_KEY', 'GEMINI_API_KEY'],
        {},
    ),
}


def setup_service_secrets(service: Service) -> None:
    """
    Load all secrets for a specific service into environment variables.

    Args:
        service: The service to load secrets for (Service.AGENTS or Service.GIGA_SUPPORT)

    Example:
        setup_service_secrets(Service.AGENTS)
    """
    if service not in _SERVICE_SECRETS:
        raise ValueError(f"Unknown service: {service}. Must be one of {list(_SERVICE_SECRETS.keys())}")

    keys, key_mappings = _SERVICE_SECRETS[service]
    add_secrets_to_env(keys=keys, key_mappings=key_mappings)

    # Common setup for all services
    os.environ["LITELLM_LOG"] = "ERROR"
