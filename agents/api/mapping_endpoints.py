import traceback

from fastapi import APIRouter, HTTPException, Security
from fastapi.responses import JSONResponse

from api.auth import require_service_auth
from logger import GlobalLogger
from metrics.mapping.call_mapping import CALL_MAPPING
from metrics.mapping.chat_mapping import CHAT_MAPPING
from metrics.mapping.email_mapping import EMAIL_MAPPING

router = APIRouter()


@router.get("/get_mapping")
async def get_mapping(
    mapping_type: str,
    _: str = Security(require_service_auth({"giga_support"})),
):
    """
    Return the mapping information for different types of communication.
    Available types: email, chat, call

    This endpoint is for internal service-to-service communication only.
    Requires Authorization: Bearer <token> header.
    """
    try:
        mapping_types = {
            "email": EMAIL_MAPPING,
            "chat": CHAT_MAPPING,
            "call": CALL_MAPPING,
        }

        if mapping_type not in mapping_types:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid mapping type. Available types: {', '.join(mapping_types.keys())}",
            )

        GlobalLogger.info(f"Mapping requested for type: {mapping_type}")
        return JSONResponse(content=mapping_types[mapping_type])
    except HTTPException:
        raise
    except Exception as e:
        GlobalLogger.error(
            "Error getting mapping",
            extra={"error": str(e), "traceback": traceback.format_exc()},
        )
        raise HTTPException(status_code=500, detail=str(e)) from e
