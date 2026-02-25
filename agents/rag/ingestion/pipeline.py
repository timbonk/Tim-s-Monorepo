import asyncio

from pydantic import BaseModel

from rag.index.elastic_helper import ingest_documents
from rag.index.models import ElasticIndex
from rag.ingestion.config import IngestionConfig
from rag.models import RAGDocument


class IngestionPipeline(BaseModel):
    """Ingestion pipeline"""

    config: IngestionConfig

    async def chunk_document(self, document: RAGDocument) -> list[RAGDocument]:
        """Chunk the document"""
        # TODO: chunking and preprocessing the chunks needs to be done here
        return [document]

    async def ingest(self, documents: list[RAGDocument], index: ElasticIndex) -> None:
        """Ingest all the documents"""

        final_docs: list[RAGDocument] = []
        for document in documents:
            final_docs.extend(await self.chunk_document(document))

        tasks = [
            document.compute_vector_embedding(index.embedding_model) for document in final_docs
        ]

        await asyncio.gather(*tasks)

        await ingest_documents(index, final_docs)
        return
