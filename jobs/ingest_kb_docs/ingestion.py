import asyncio
import logging
from typing import List, Optional

from shared.utils.embedding_utils import EmbeddingModel

from elastic.client import ElasticClient
from ingest_kb_docs.kb_models import ElasticIndex, TextDocument

elastic_client = ElasticClient()
logger = logging.getLogger(__name__)


async def get_index(index_name: str) -> Optional[ElasticIndex]:
    """Retrieve index details; returns None if not found"""
    exists = await elastic_client.client.indices.exists(index=index_name)
    if not exists:
        return None

    mapping = await elastic_client.client.indices.get_mapping(index=index_name)
    mapping = mapping[index_name]["mappings"]

    meta = mapping.get("_meta", {})
    embedding_model = meta.get("embedding_model", EmbeddingModel.GEMINI_001)
    org_id = meta.get("org_id")

    return ElasticIndex(
        index_name=index_name,
        index_mapping=mapping,
        org_id=org_id,
        embedding_model=embedding_model,
    )


async def ingest_documents(index: ElasticIndex, docs: List[TextDocument]):
    """Ingest documents into Elasticsearch"""
    payloads = []
    for d in docs:
        source = d.elastic_document.copy()
        source["id"] = d.id_hash  # required by ElasticClient.bulk_index
        payloads.append(source)

    await elastic_client.bulk_index(
        index=index.index_name, docs=payloads, mapping=None  # index already exists
    )


class IngestionPipeline:
    def __init__(self, index: ElasticIndex, batch_size: int = 50):
        self.index = index
        self.batch_size = batch_size

    async def chunk_document(self, document: TextDocument) -> List[TextDocument]:
        # TODO: implement advanced chunking; placeholder returns original doc
        return [document]

    async def ingest(self, documents: List[TextDocument]):
        """Ingest documents in batches for better reliability."""
        final_docs: List[TextDocument] = []
        for doc in documents:
            final_docs.extend(await self.chunk_document(doc))

        total_ingested = 0
        
        # Process in batches
        for i in range(0, len(final_docs), self.batch_size):
            batch = final_docs[i:i + self.batch_size]

            # 1. Compute embeddings, but skip docs that error out so the rest can proceed.
            tasks = [d.compute_vector_embedding(self.index.embedding_model) for d in batch]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            successful_docs: List[TextDocument] = []
            for doc, result in zip(batch, results):
                if isinstance(result, Exception):
                    doc_identifier = doc.source or (doc.title if doc.title else "<untitled>")
                    logger.error(
                        "Skipping document during embedding due to error: %s | %s",
                        doc_identifier,
                        result,
                    )
                else:
                    successful_docs.append(doc)

            if not successful_docs:
                logger.warning("All documents in batch %d failed embedding; skipping ingest", i // self.batch_size + 1)
                continue

            # 2. Index this batch immediately
            await ingest_documents(self.index, successful_docs)
            total_ingested += len(successful_docs)

        return {"ingested": total_ingested}
