import modal

from elastic.client import ElasticClient
from utils.conditional_modal import conditional_modal
from utils.modal_image import create_base_jobs_image

# Initialize Modal app
app = modal.App('elastic')

# Define secrets
secrets = [
    modal.Secret.from_name("aws-env-secrets")
]

# Define image with necessary packages
image = create_base_jobs_image()

@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,    
    timeout=3600 * 3, # 3 hours
    schedule=modal.Cron("*/5 * * * *")  # Run every 5 minutes
)
async def periodic_signal_analysis():
    """Performs periodic Elasticsearch maintenance (e.g., bulk-expiry updates)."""
    elastic_client = ElasticClient()
    await elastic_client.bulk_update_expired_documents()
