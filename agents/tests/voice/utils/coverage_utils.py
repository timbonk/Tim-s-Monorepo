import logging
import os

logger = logging.getLogger(__name__)


def init_coverage():
    if "COV_CORE_SOURCE" in os.environ:
        try:
            from pytest_cov.embed import init

            init()
        except Exception as exc:
            logger.error(
                "pytest-cov: Failed to setup subprocess coverage. "
                "Environ: {!r} "
                "Exception: {!r}\n".format(
                    {k: v for k, v in os.environ.items() if k.startswith("COV_CORE")}, exc
                )
            )
