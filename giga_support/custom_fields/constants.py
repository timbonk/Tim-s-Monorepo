"""Constants for custom field feedback functionality."""

# Number of similar feedback items to include in LLM context
CF_FEEDBACK_TOP_K = 3

# Minimum cosine similarity threshold for filtering feedback
CF_FEEDBACK_SIM_THRESHOLD = 0.78

# Number of feedback candidates to consider before filtering
CF_FEEDBACK_CANDIDATE_LIMIT = 500

