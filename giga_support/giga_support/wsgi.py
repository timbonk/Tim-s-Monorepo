"""
WSGI config for giga_support project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.0/howto/deployment/wsgi/
"""

import atexit
import asyncio
import os

# ✅ 1. Tell Django which settings to use *before* it is imported anywhere
settings_module = (
    'giga_support.production'
    if 'WEBSITE_HOSTNAME' in os.environ
    else 'giga_support.settings'
)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', settings_module)

# ✅ 2. Setup API keys for LLM providers
from shared.utils.vault import Service, setup_service_secrets

setup_service_secrets(Service.GIGA_SUPPORT)

# ✅ 3. Register cleanup for HTTP sessions on shutdown
from shared.utils.http_client import HTTPClientManager

atexit.register(lambda: asyncio.run(HTTPClientManager.close_all()))

# ✅ 4. Now it is safe to run code that instruments Django
import giga_support.otel_setup

from django.core.wsgi import get_wsgi_application

_django_app = get_wsgi_application()


def application(environ, start_response):
    """WSGI entrypoint — short-circuit /health before Django's middleware chain.

    Kubernetes probes send Host: <pod-ip> which Django's ALLOWED_HOSTS rejects.
    OTel's DjangoInstrumentor inserts its middleware at position 0, calling
    request.get_host() before our Django middleware can intercept. Handling
    it here at the WSGI level avoids the problem entirely.
    """
    if environ.get("REQUEST_METHOD") == "GET" and environ.get("PATH_INFO") in ("/health", "/health/"):
        start_response("200 OK", [("Content-Type", "application/json")])
        return [b'{"status": "ok"}']
    return _django_app(environ, start_response)
