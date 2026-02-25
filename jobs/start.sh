#!/bin/bash
set -e

cd /app/jobs

# Activate virtual environment
source venv/bin/activate

# Start the FastAPI server
exec uvicorn main:fast_api_app --host 0.0.0.0 --port 8081

