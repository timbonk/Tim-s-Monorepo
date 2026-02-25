#! /bin/bash

venv/bin/python3 livekit_worker.py download-files

# Use exec to run the command in the foreground. Signals will be forwarded to the livekit worker.
if [ "$ENV" = "local" ]; then
    exec venv/bin/python3 livekit_worker.py dev
else
    exec venv/bin/python3 livekit_worker.py start
fi
