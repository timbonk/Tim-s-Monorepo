from analytics.types import InsightClusterConfig

def get_default_cluster_config():
    return InsightClusterConfig(enabled=True).model_dump(mode = "json")