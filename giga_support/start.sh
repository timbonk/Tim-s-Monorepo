#!/bin/bash
set -e

# Collect static files
./venv/bin/python manage.py collectstatic --noinput

# Start gunicorn
exec ./venv/bin/gunicorn giga_support.wsgi --bind 0.0.0.0:8000 --threads 4
