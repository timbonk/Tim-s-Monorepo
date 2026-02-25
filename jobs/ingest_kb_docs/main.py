from typing import Dict, List

import modal

from ingest_kb_docs.clients.s3 import s3_client
from ingest_kb_docs.ingestion import (
    IngestionPipeline,
    get_index,
)
from ingest_kb_docs.kb_models import (
    IngestionRequest,
    TextDocument,
    jsonl_to_text_documents,
)
from utils.conditional_modal import conditional_modal
from utils.modal_image import create_base_jobs_image

app = modal.App("ingest-kb-docs")

secrets = [modal.Secret.from_name("aws-env-secrets")]

image = create_base_jobs_image()

@conditional_modal(
    app=app, image=image, secrets=secrets, timeout=600  # 10 minutes for now
)
async def ingest_documents(request: IngestionRequest):
    json_content: List[Dict] = s3_client.read_content_from_url(
        s3_url=f"s3://gigaml-kb-data/{request.file_name}"
    )
    text_docs: List[TextDocument] = jsonl_to_text_documents(
        json_content, request.knowledge_base_id
    )

    # Retrieve existing index; fail fast if missing
    elastic_index = await get_index(request.index)
    if elastic_index is None:
        raise RuntimeError(f"Elasticsearch index {request.index} does not exist")
    pipeline = IngestionPipeline(index=elastic_index, batch_size=50)
    result = await pipeline.ingest(text_docs)
    return {"status": "success", "ingested": result["ingested"]}
