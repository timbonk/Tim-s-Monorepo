"""Constants for ingest_transcripts package."""

# Default maximum number of files to enumerate from a Drive folder when unspecified
DEFAULT_MAX_FILES: int = 1000

# Hard ceiling for user-specified Drive ingestion batch sizes
MAX_GDRIVE_FILES: int = 30_000

# Concurrency for Speechmatics transcriptions (simultaneous jobs)
BATCH_SIZE: int = 3
