INSIGHT_LLM_BATCH_SIZE = 10
VOICE_RESPONSE_SEPARATOR = "## IMPORTANT RESPONSE GUIDELINES ##"

# ---------------------------------------------------------------
# Clustering thresholds used by insights_run.py
# ---------------------------------------------------------------
# Fraction of tickets that defines the minimum cluster size for the
# first-pass (EOM) HDBSCAN run. 0.01 → 1 % of total tickets.
BASE_CLUSTER_FRACTION = 0.01

# Fraction of tickets that defines the minimum cluster size for the
# second-pass (leaf-mode) HDBSCAN run on noise points.
NOISE_CLUSTER_FRACTION = 0.005  # 0.5 % of total tickets

# Absolute lower bounds for the two clustering passes.
MIN_CLUSTER_ABS = 3          # ≥ 3 tickets for the first pass
MIN_NOISE_CLUSTER_ABS = 2    # ≥ 2 tickets for the second pass