"""
Email index settings configuration.

We only declare settings we manage explicitly so updates are minimal and safe.
For now, we manage `index.final_pipeline`.
"""

EMAIL_SETTINGS = {
    "settings": {
        "index": {
            # `auto-updated-at` updates `updated_at` to the current timestamp
            "final_pipeline": "auto-updated-at",
        }
    }
}
