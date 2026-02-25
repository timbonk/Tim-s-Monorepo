from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from shared import MAX_RECORDING_URL_EXPIRY_SECONDS, MIN_RECORDING_URL_EXPIRY_SECONDS

from api.auth import AuthenticatedUser, require_auth
from api.external.custom_get_call_fields import get_custom_data
from api.external.models import GetCallResponse, SimplifiedCallResponse
from api.external.simplified_call import build_simplified_call_from_es_doc
from api.external.utils import transform_es_doc_to_response_model
from api.external.voice_service import VoiceService
from logger import GlobalLogger
from voice.metrics.types import CallStatus

# Initialize repository
call_repository = VoiceService()
call_status_values = [status.value for status in CallStatus]

# API Router
router = APIRouter()


def _get_recording_expiry_from_doc(doc: dict[str, Any]) -> int:
    """Extract recording URL expiry from the agent_config blob stored in ES."""
    agent_config = doc.get('agent_config') or {}
    recording_config = agent_config.get('recording_config') or {}
    raw_expiry = recording_config.get('recording_url_expiry_seconds') or MIN_RECORDING_URL_EXPIRY_SECONDS
    return max(MIN_RECORDING_URL_EXPIRY_SECONDS, min(MAX_RECORDING_URL_EXPIRY_SECONDS, raw_expiry))

@router.get("/get-call-by-call-id/{call_id}", response_model=GetCallResponse)
async def get_call_by_call_id_route(
    call_id: str,
    user: AuthenticatedUser = Depends(require_auth),
):
    """Retrieve call details by call_id."""
    org_id = user.org_id
    GlobalLogger.set_context(call_id=call_id, org_id=org_id, ticket_medium="voice")

    # Fetch call document
    doc = await call_repository.get_call_by_id(call_id, org_id)

    # Transform to response model
    try:
        response_data = transform_es_doc_to_response_model(doc)
        expires_in = _get_recording_expiry_from_doc(doc)
        response_data['recording_url'] = await call_repository.get_recording_url(
            response_data['recording_url'], expires_in=expires_in
        )
        try:
            response_data['custom_data'] = get_custom_data(response_data, doc, org_id)
        except Exception as e:
            GlobalLogger.error(f"Error getting custom data: {e!s}", extra={"call_id": call_id})
            response_data['custom_data'] = {}

        if response_data.get('status') not in call_status_values:
            response_data['status'] = CallStatus.USER_ENDED.value

        return GetCallResponse(**response_data)
    except ValueError as e:
        GlobalLogger.error(f"Error transforming call data: {e!s}", extra={"call_id": call_id})
        raise HTTPException(status_code=500, detail="Error processing call data") from None


@router.get("/get-call-by-external-conversation-id/{external_conversation_id}", response_model=GetCallResponse)
async def get_call_by_external_id_route(
    external_conversation_id: str,
    user: AuthenticatedUser = Depends(require_auth),
):
    """Retrieve call details by external_conversation_id."""
    org_id = user.org_id
    GlobalLogger.set_context(external_conversation_id=external_conversation_id, org_id=org_id, ticket_medium="voice")

    # Fetch call document
    doc = await call_repository.get_call_by_external_id(external_conversation_id, org_id)

    # Transform to response model
    try:
        response_data = transform_es_doc_to_response_model(doc)
        expires_in = _get_recording_expiry_from_doc(doc)
        response_data['recording_url'] = await call_repository.get_recording_url(
            response_data['recording_url'], expires_in=expires_in
        )
        try:
            response_data['custom_data'] = get_custom_data(response_data, doc, org_id)
        except Exception as e:
            GlobalLogger.error(f"Error getting custom data: {e!s}", extra={"external_conversation_id": external_conversation_id})
            response_data['custom_data'] = {}

        if response_data.get('status') not in call_status_values:
            response_data['status'] = CallStatus.USER_ENDED.value

        return GetCallResponse(**response_data)
    except ValueError as e:
        GlobalLogger.error(f"Error transforming call data: {e!s}",
                           extra={"external_conversation_id": external_conversation_id})
        raise HTTPException(status_code=500, detail="Error processing call data") from None


def _validate_e164_params(to_number: str | None, from_number: str | None) -> None:
    """Validate E.164 phone number parameters."""
    if not to_number and not from_number:
        raise HTTPException(status_code=400, detail="At least one of to_number or from_number is required")

    if to_number and not to_number.startswith('+'):
        raise HTTPException(status_code=400, detail="to_number must be in E.164 format (start with +)")

    if from_number and not from_number.startswith('+'):
        raise HTTPException(status_code=400, detail="from_number must be in E.164 format (start with +)")


async def _transform_call_doc(doc: dict, org_id: str, to_number: str | None, from_number: str | None) -> GetCallResponse:
    """Transform an ES call document to a GetCallResponse."""
    response_data = transform_es_doc_to_response_model(doc)
    expires_in = _get_recording_expiry_from_doc(doc)
    try:
        response_data['recording_url'] = await call_repository.get_recording_url(
            response_data['recording_url'], expires_in=expires_in
        )
    except Exception as e:
        GlobalLogger.error(f"Error getting recording URL: {e!s}", extra={"to_number": to_number, "from_number": from_number})
        response_data['recording_url'] = None
    try:
        response_data['custom_data'] = get_custom_data(response_data, doc, org_id)
    except Exception as e:
        GlobalLogger.error(f"Error getting custom data: {e!s}", extra={"to_number": to_number, "from_number": from_number})
        response_data['custom_data'] = {}

    if response_data.get('status') not in call_status_values:
        response_data['status'] = CallStatus.USER_ENDED.value

    return GetCallResponse(**response_data)


@router.get("/get-calls-by-customer-e164", response_model=list[GetCallResponse])
async def get_calls_by_customer_e164_route(
    to_number: str = Query(default=None, description="Phone number in E.164 format (must start with +)"),
    from_number: str = Query(default=None, description="Phone number in E.164 format (must start with +)"),
    limit: int = Query(default=1, ge=1, le=10, description="Maximum number of calls to return"),
    user: AuthenticatedUser = Depends(require_auth),
):
    """Retrieve recent calls by customer phone number. Provide to_number, from_number, or both."""
    org_id = user.org_id
    GlobalLogger.set_context(to_number=to_number, from_number=from_number, org_id=org_id, ticket_medium="voice")

    _validate_e164_params(to_number, from_number)

    # Fetch call documents
    docs = await call_repository.get_calls_by_customer_e164(org_id, limit, to_number=to_number, from_number=from_number)

    # Transform to response models
    calls = []
    for doc in docs:
        try:
            call = await _transform_call_doc(doc, org_id, to_number, from_number)
            calls.append(call)
        except ValueError as e:
            GlobalLogger.error(f"Error transforming call data: {e!s}", extra={"to_number": to_number, "from_number": from_number})
            continue

    return calls


@router.get("/get-latest-call-by-customer-e164", response_model=GetCallResponse)
async def get_latest_call_by_customer_e164_route(
    to_number: str = Query(default=None, description="Phone number in E.164 format (must start with +)"),
    from_number: str = Query(default=None, description="Phone number in E.164 format (must start with +)"),
    user: AuthenticatedUser = Depends(require_auth),
):
    """Retrieve the most recent call by customer phone number. Provide to_number, from_number, or both."""
    org_id = user.org_id
    GlobalLogger.set_context(to_number=to_number, from_number=from_number, org_id=org_id, ticket_medium="voice")

    _validate_e164_params(to_number, from_number)

    # Fetch the most recent call document
    docs = await call_repository.get_calls_by_customer_e164(org_id, limit=1, to_number=to_number, from_number=from_number)

    if not docs:
        raise HTTPException(status_code=404, detail="No calls found for the provided phone number(s)")

    return await _transform_call_doc(docs[0], org_id, to_number, from_number)

@router.get("/get-simplified-call-by-customer-e164", response_model=SimplifiedCallResponse)
async def get_simplified_call_by_customer_e164_route(
    to_number: str = Query(default=None, description="Phone number in E.164 format (must start with +)"),
    from_number: str = Query(default=None, description="Phone number in E.164 format (must start with +)"),
    user: AuthenticatedUser = Depends(require_auth),
):
    """Retrieve simplified call data with global variables by customer phone numbers. Provide to_number, from_number, or both."""
    org_id = user.org_id
    GlobalLogger.set_context(to_number=to_number, from_number=from_number, org_id=org_id, ticket_medium="voice")

    _validate_e164_params(to_number, from_number)

    docs = await call_repository.get_calls_by_customer_e164(org_id, limit=1, to_number=to_number, from_number=from_number)
    if not docs:
        raise HTTPException(status_code=404, detail="No calls found for the provided phone number(s)")

    doc = docs[0]
    expires_in = _get_recording_expiry_from_doc(doc)
    try:
        recording_url = await call_repository.get_recording_url(
            doc.get("recording_url"), expires_in=expires_in
        )
    except Exception as e:
        GlobalLogger.error(f"Error getting recording URL: {e!s}", extra={"to_number": to_number, "from_number": from_number})
        recording_url = None

    payload = build_simplified_call_from_es_doc(doc, recording_url)
    return SimplifiedCallResponse(**payload)
