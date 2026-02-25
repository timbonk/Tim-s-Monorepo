"""
Agents service-specific router configuration.

Configures litellm settings (callbacks, drop_params) for the agents service,
then imports and re-exports the router from shared.
"""

import litellm

from clients.elastic_logger import ElasticsearchLogger

# Configure litellm for agents service
litellm.callbacks = [ElasticsearchLogger()]
litellm.drop_params = True

# Import router from shared (router will use the litellm config above)
from shared.clients.router import (  # noqa: E402
    SUPPORTED_MODELS,
    router,
)

# Backward compatibility aliases (deprecated - use `router` instead)

__all__ = ["SUPPORTED_MODELS", "router"]
