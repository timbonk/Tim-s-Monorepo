from typing import Any

from fastapi import HTTPException
from shared.utils.s3_client import S3Client
from shared.utils.vault import get_secret_async

from logger import GlobalLogger
from metrics.constants import CALL_INDEX_PREFIX, READ_ALIAS_SUFFIX
from metrics.elastic_client import ElasticClient
from metrics.utils import MetricsType


class VoiceService:
    """Handles data access for call-related operations."""

    def __init__(self):
        # Initialize Elasticsearch client
        self.client = ElasticClient(metrics_type=MetricsType.CALL)

    def _get_index(self, org_id: str) -> str:
        """Get the read alias for the given org."""
        return f"{CALL_INDEX_PREFIX}{org_id}{READ_ALIAS_SUFFIX}"

    async def get_call_by_id(self, call_id: str, org_id: str) -> dict[str, Any]:
        """
        Fetch a call document by its call_id.

        Args:
            call_id: The unique identifier for the call
            org_id: The org_id for access control and index selection

        Returns:
            The call document from Elasticsearch

        Raises:
            HTTPException: If the call is not found or there's an error
        """
        index_name = self._get_index(org_id)

        try:
            doc = await self.client.get_doc(index=index_name, id=call_id)
            if not doc:
                GlobalLogger.error(
                    f"Call {call_id} not found",
                    extra={"call_id": call_id, "org_id": org_id}
                )
                raise HTTPException(status_code=404, detail="Call not found")

            return doc
        except HTTPException:
            # Re-raise HTTP exceptions
            raise
        except Exception as e:
            GlobalLogger.error(
                f"Error fetching call {call_id}: {e!s}",
                extra={"index": index_name}
            )
            raise HTTPException(status_code=500, detail="Error retrieving call data") from None

    async def get_call_by_external_id(self, external_id: str, org_id: str) -> dict[str, Any]:
        """
        Fetch a call document by its external_conversation_id.

        Args:
            external_id: The external conversation ID
            org_id: The org_id for access control and index selection

        Returns:
            The call document from Elasticsearch

        Raises:
            HTTPException: If the call is not found or there's an error
        """
        index_name = self._get_index(org_id)

        try:
            docs = await self.client.search_docs_by_field(
                index=index_name,
                field="external_conversation_id",
                value=external_id,
                size=1
            )

            if not docs:
                GlobalLogger.error(
                    f"Call with external_id {external_id} not found",
                    extra={"external_id": external_id, "org_id": org_id}
                )
                raise HTTPException(status_code=404, detail="Call not found")

            return docs[0]
        except HTTPException:
            # Re-raise HTTP exceptions
            raise
        except Exception as e:
            GlobalLogger.error(
                f"Error fetching call with external_id {external_id}: {e!s}",
                extra={"index": index_name}
            )
            raise HTTPException(status_code=500, detail="Error retrieving call data") from None

    async def get_recording_url(self, object_url: str, expires_in: int = 3600) -> str:
        """
        Return the presigned url for the call recording.

        Args:
            object_url: The S3 object URL
            expires_in: URL expiry in seconds (default 1 hour)
        """
        bucket_name = await get_secret_async('CALL_RECORDING_BUCKET_NAME')
        s3_client = S3Client(bucket_name=bucket_name)
        return await s3_client.get_presigned_url(object_url, expires_in=expires_in)

    async def get_calls_by_customer_e164(
        self,
        org_id: str,
        limit: int = 1,
        to_number: str | None = None,
        from_number: str | None = None
    ) -> list[dict[str, Any]]:
        """
        Fetch calls matching the provided phone number(s).

        Args:
            org_id: The org_id for access control and index selection
            limit: Maximum number of calls to return (default 1, max 10)
            to_number: Phone number to match against to_number field
            from_number: Phone number to match against from_number field

        Returns:
            List of call documents from Elasticsearch
        """
        index_name = self._get_index(org_id)
        limit = max(1, min(limit, 10))

        # Build query based on provided parameters
        must_clauses = []
        if to_number:
            must_clauses.append({"term": {"to_number": to_number}})
        if from_number:
            must_clauses.append({"term": {"from_number": from_number}})

        try:
            query_body = {
                "size": limit,
                "sort": [{"created_at": {"order": "desc"}}],
                "query": {
                    "bool": {
                        "must": must_clauses
                    }
                }
            }
            response = await self.client.client.search(index=index_name, body=query_body)
            return [hit["_source"] for hit in response["hits"]["hits"]]
        except Exception as e:
            GlobalLogger.error(
                f"Error fetching calls for to_number={to_number}, from_number={from_number}: {e!s}",
                extra={"index": index_name, "org_id": org_id}
            )
            raise HTTPException(status_code=500, detail="Error retrieving call data") from None
