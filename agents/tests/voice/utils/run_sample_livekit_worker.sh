#! /bin/bash

python3 -m tests.voice.utils.sample_livekit_worker download-files
exec python3 -m tests.voice.utils.sample_livekit_worker start
