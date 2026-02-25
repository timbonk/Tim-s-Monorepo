import random

from agents.base.types import Identity, IdentityConfig


def select_identity(config: IdentityConfig) -> Identity:
    """Select an identity based on the configured strategy"""
    if config.strategy == "random":
        # Get probabilities in order of identity indices
        probabilities = [config.probabilities[i] for i in range(len(config.identities))]
        # Use random.choices which handles probability weights
        selected_identity = random.choices(
            config.identities,
            weights=probabilities,
            k=1
        )[0]
        return selected_identity
    else:
        raise ValueError(f"Unsupported strategy: {config.strategy}")
