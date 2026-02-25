# Recording URL expiry constants
# These values match AWS presigned URL limits and product requirements
MIN_RECORDING_URL_EXPIRY_SECONDS = 3600  # 1 hour
MAX_RECORDING_URL_EXPIRY_SECONDS = 604800  # 7 days

# SDK versioning and compatibility
# Minimum SDK version accepted by API endpoints (server compatibility floor)
MIN_SUPPORTED_SDK_VERSION = "v0.1.0"
# Maximum SDK version currently accepted by API endpoints.
# Keep this conservative while the API is only validated against 0.1.x clients.
MAX_SUPPORTED_SDK_VERSION = "v0.2.1"
# Latest SDK version written to exported repos (recommended client version)
LATEST_SUPPORTED_GIGA_SDK_VERSION = "v0.2.1"
# Source repository for giga-sdk installs in exported repos
GIGA_SDK_REPO = "https://github.com/GigaML/giga-sdk.git"
