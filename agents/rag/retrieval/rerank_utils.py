#utils for reranking - as we need to call separate apis

from shared.utils.http_client import HTTPClientManager
from shared.utils.vault import get_secret_async

from logger import GlobalLogger
from rag.models import RAGDocument
from rag.retrieval.config import RetrievalConfig


async def rerank_docs(
    docs: list[RAGDocument],
    query: str,
    config: RetrievalConfig
) -> dict[int, float]:
    """Rerank the documents and return a dictionary mapping document indices to similarity scores"""

    #this code assumes we check for similarity using only the content - validate with experiments TODO
    voyage_api_key = await get_secret_async('VOYAGE_API_KEY')
    session = await HTTPClientManager.get_session()
    async with session.post(
        url="https://api.voyageai.com/v1/rerank",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {voyage_api_key}"
        },
        json={
            "model": config.reranker,
            "query": query,
            "documents": [doc.content for doc in docs]
        }
    ) as response:
        response_json = await response.json()

        # Check for errors
        if response.status != 200:
            GlobalLogger.error(
                f"Voyage AI rerank API error: status={response.status}, response={response_json}"
            )
            return {}

        # Validate response structure
        if 'data' not in response_json:
            GlobalLogger.error(
                f"Unexpected Voyage AI response format: {response_json}"
            )
            return {}

    final_response = {}

    for item in response_json['data']:
        final_response[item['index']] = item['relevance_score']

    return final_response
