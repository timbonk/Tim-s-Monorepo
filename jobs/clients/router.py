"""
Jobs service-specific router configuration.

Configures litellm settings (callbacks, drop_params) for the jobs service,
then imports and re-exports the router from shared.
"""

import litellm

from clients.elastic_logger import ElasticsearchLogger


def configure_litellm_for_jobs() -> None:
    """Apply jobs-specific litellm configuration."""
    litellm.callbacks = [ElasticsearchLogger()]
    litellm.drop_params = True


configure_litellm_for_jobs()

# Import router from shared (router will use the litellm config above)
from shared.clients.router import (  # noqa: E402
    SUPPORTED_MODELS,
    router,
)

__all__ = ["router", "SUPPORTED_MODELS", "configure_litellm_for_jobs"]
