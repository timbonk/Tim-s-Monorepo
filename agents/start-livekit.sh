#!/bin/bash
set -e

cd /app/agents

# Activate virtual environment
source venv/bin/activate

python3 livekit_worker.py download-files

# Use exec to run the command in the foreground. Signals will be forwarded to the livekit worker.
exec python3 livekit_worker.py dev


