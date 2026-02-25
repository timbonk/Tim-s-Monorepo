#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import logging
import os
import sys

from dotenv import load_dotenv

# Silence noisy logs
logging.getLogger('urllib3').setLevel(logging.ERROR)
logging.getLogger('elastic_transport').setLevel(logging.ERROR)
logging.getLogger('elasticsearch').setLevel(logging.ERROR)
logging.getLogger('botocore').setLevel(logging.ERROR)


def main():
    """Run administrative tasks."""
    settings_module = 'giga_support.production' if 'WEBSITE_HOSTNAME' in os.environ else 'giga_support.settings'
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', settings_module)

    # Load environment variables for local dev
    if settings_module == 'giga_support.settings':
        load_dotenv(override=True)

    # Setup API keys for LLM providers
    from shared.utils.vault import Service, setup_service_secrets
    setup_service_secrets(Service.GIGA_SUPPORT)

    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
