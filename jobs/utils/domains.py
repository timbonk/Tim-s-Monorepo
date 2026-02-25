"""Domain utilities for Modal deployments.

Uses shared service_urls module for consistent domain resolution.
"""

import os

from shared.utils.service_urls import (
    DEFAULT_ENV,
    ENV_LOCAL,
)
from shared.utils.service_urls import (
    get_jobs_domain as get_jobs_domain_util,
)


def get_jobs_domain_for_modal():
    """Return the jobs custom domain used by Modal deployment.

    This helper is only for Modal's ``custom_domains`` configuration.
    Modal expects a real domain value, so ``ENV=local`` is invalid here
    (local resolves to ``0.0.0.0:8081`` in service URL utilities).
    """
    env = os.getenv("ENV") or DEFAULT_ENV

    if env == ENV_LOCAL:
        raise ValueError(
            "ENV=local is not valid for Modal custom_domains. "
            "Use ENV=dev/preview/prod for Modal deployment, "
            "or run locally via uvicorn without Modal custom domain binding."
        )

    return get_jobs_domain_util(env)
