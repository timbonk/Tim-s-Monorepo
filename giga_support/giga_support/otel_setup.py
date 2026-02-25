"""OpenTelemetry setup for the giga_support Django service.

This module is imported by ``giga_support.wsgi`` to initialise tracing and
instrumentation *before* Django begins handling requests.

Tracing setup (TracerProvider, exporters) is handled by LoggerManager.
This file only adds Django-specific instrumentors.
"""

import logging

from opentelemetry.instrumentation.django import DjangoInstrumentor
from opentelemetry.instrumentation.psycopg import PsycopgInstrumentor

from shared import LoggerManager, Service

# ---------------------------------------------------------------------------
# Initialize tracing via LoggerManager (handles TracerProvider + exporters)
# Use DEBUG level for Django development (matches giga_support/logger.py)
# ---------------------------------------------------------------------------

LoggerManager.configure(Service.GIGA_SUPPORT, log_level=logging.DEBUG)

# ---------------------------------------------------------------------------
# Django-specific instrumentors
# ---------------------------------------------------------------------------

# Instrument Django (idempotent)
DjangoInstrumentor().instrument(is_sql_commentor_enabled=True)
PsycopgInstrumentor().instrument()
