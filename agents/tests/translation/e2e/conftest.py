"""Translation E2E test conftest — extends root blockbuster config.

litellm's logging worker triggers a lazy import chain
(fastapi → pydantic → email-validator → importlib.metadata) that performs
metadata reads blockbuster flags as blocking. Our e2e subprocess log helpers
also perform synchronous file writes for captured stdout/stderr.
"""

from collections.abc import Iterator

import pytest
from blockbuster import BlockBuster, blockbuster_ctx


@pytest.fixture(autouse=True)
def detect_blocking_calls() -> Iterator[BlockBuster]:
    with blockbuster_ctx() as bb:
        bb.functions["os.stat"].deactivate()
        bb.functions["os.access"].deactivate()
        bb.functions["os.read"].deactivate()
        bb.functions["io.BufferedReader.read"].deactivate()
        bb.functions["io.BufferedWriter.write"].deactivate()
        bb.functions["io.TextIOWrapper.read"].deactivate()
        bb.functions["io.TextIOWrapper.write"].deactivate()
        yield bb
