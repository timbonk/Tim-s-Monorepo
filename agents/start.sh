#!/bin/bash
set -e

cd /app/agents

# Activate virtual environment
source venv/bin/activate

# Start the FastAPI server on port 8000
exec uvicorn main:app --host 0.0.0.0 --port 8080

