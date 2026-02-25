#!/usr/bin/env python3
"""Pre-download plugin files during Docker build."""

from livekit.plugins.turn_detector.base import EOUPlugin
from livekit.plugins.turn_detector.english import _EUORunnerEn
from livekit.plugins.turn_detector.multilingual import _EUORunnerMultilingual

# Download turn detector models from HuggingFace Hub
print("Downloading English turn detector model...")
EOUPlugin(_EUORunnerEn).download_files()

print("Downloading Multilingual turn detector model...")
EOUPlugin(_EUORunnerMultilingual).download_files()

print("All turn detector models downloaded successfully!")
