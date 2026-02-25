import asyncio
import traceback

from livekit import api
from livekit.agents import JobContext
from livekit.protocol import sip as proto_sip
from pydantic import BaseModel

from logger import GlobalLogger
from voice.pipeline.latency_manager import LatencyManager

_OUTBOUND_CALL_MAX_WAIT_TIME = 45  # seconds

class OutboundCallResult(BaseModel):
    """Represents the result of an outbound call operation.

    Attributes:
        success (bool): Whether the call was successful
        participant_id (Optional[str]): The ID of the participant if the call was successful
        error_message (Optional[str]): Error message if the call failed
        call_status (Optional[str]): The final SIP call status
    """
    success: bool
    participant_id: str | None = None
    error_message: str | None = None
    call_status: str | None = None

async def make_outbound_call(
    mobile_number: str,
    outbound_trunk_sid: str,
    room_name: str,
    participant_identity: str,
    ctx: JobContext,
    livekit_client: api.LiveKitAPI,
    dtmf: str = "",
    sip_headers: dict[str, str] | None = None,
    latency_manager: LatencyManager | None = None,
) -> OutboundCallResult:
    """Makes an outbound call by creating a new SIP participant and inviting them to join the room.

    This method creates a new SIP participant for the target phone number and connects them
    to the specified room. It uses the provided outbound trunk for routing the call.

    Args:
        mobile_number (str): The target phone number to call
        outbound_trunk_sid (str): The SIP trunk identifier used for routing the outbound call
        room_name (str): The name of the LiveKit room where the call is taking place
        participant_identity (str): The unique identifier for the new participant
        ctx (JobContext): The job context for managing the operation
        livekit_client (api.LiveKitAPI, optional): The LiveKit API client to use. If not provided, a new one will be created.

    Returns:
        OutboundCallResult: An object containing information about the result of the outbound call
    """
    GlobalLogger.info(f"Creating SIP participant for outbound call to {mobile_number}")
    if latency_manager:
        latency_manager.mark_dial_started()

    try:
        # Create participant request
        GlobalLogger.info(f"Making a create sip participant request to livekit using outbound_trunk_sid: {outbound_trunk_sid}, mobile_number: {mobile_number}, room_name: {room_name}, participant_identity: {participant_identity}")
        create_participant_request = proto_sip.CreateSIPParticipantRequest(
            sip_trunk_id=outbound_trunk_sid,
            sip_call_to=mobile_number,
            room_name=room_name,
            participant_identity=f"sip_{mobile_number}",
            participant_name=f"Phone {mobile_number}",
            play_dialtone=True,
            dtmf=dtmf,
            headers=sip_headers or {},
        )

        GlobalLogger.info(
            "Creating SIP participant",
            extra={
                "create_request": repr(create_participant_request)
            }
        )
        response = await livekit_client.sip.create_sip_participant(create_participant_request)
        GlobalLogger.info(
            f"Created SIP participant response and the response is {response}",
            extra={
                "response": str(response)
            }
        )

        # Wait for the new participant to join the room
        GlobalLogger.info(f"Waiting for participant {response.participant_identity} to join the room")
        participant = await ctx.wait_for_participant(identity=response.participant_identity)

        # Get initial call status
        call_status = participant.attributes.get("sip.callStatus")
        GlobalLogger.info(f"Initial call status: {call_status}")

        # Wait for call status to change to active or something unexpected
        # Initial status is typically "dialing" or "ringing"
        in_progress_statuses = ["dialing", "ringing", None]

        # Poll for status change (max 45 seconds)
        max_wait_time = _OUTBOUND_CALL_MAX_WAIT_TIME  # seconds
        poll_interval = 1  # seconds
        waited_time = 0
        dialing_count = 0  # Count how many times we've seen "dialing" status

        while call_status in in_progress_statuses and waited_time < max_wait_time:
            await asyncio.sleep(poll_interval)
            waited_time += poll_interval

            # Update call status
            call_status = participant.attributes.get("sip.callStatus")
            GlobalLogger.info(f"Updated call status: {call_status}")

            # Count consecutive "dialing" status occurrences. This finishing means the phone number is not reachable
            if call_status == "dialing":
                dialing_count += 1
                # If in dialing state for more than 20 loops, return failure
                if dialing_count > 20:
                    GlobalLogger.info("Call was in dialing state for more than 20 loops, returning failure")
                    return OutboundCallResult(
                        success=False,
                        error_message="Invalid phone number",
                        call_status=call_status
                    )
            else:
                dialing_count = 0  # Reset counter if status changes

            if call_status == "active":
                GlobalLogger.info("Call status is active, outbound call successful")
                if latency_manager:
                    latency_manager.mark_user_answered()
                    latency_manager.mark_call_started()
                return OutboundCallResult(
                    success=True,
                    participant_id=response.participant_id,
                    call_status=call_status
                )
            elif call_status == "automation":
                GlobalLogger.info("Call status is automation, outbound call successful")
                if latency_manager:
                    latency_manager.mark_user_answered()
                    latency_manager.mark_call_started()
                return OutboundCallResult(
                    success=True,
                    participant_id=response.participant_id,
                    call_status=call_status
                )
            elif call_status is not None and call_status not in in_progress_statuses:
                GlobalLogger.info(f"Call status changed to {call_status}, outbound call failed")
                return OutboundCallResult(
                    success=False,
                    error_message=f"Call failed with status: {call_status}",
                    call_status=call_status
                )

        # Check if we timed out or got final status
        if waited_time >= max_wait_time:
            GlobalLogger.info(f"Timed out waiting for call status to change from {call_status}")
            return OutboundCallResult(
                success=False,
                error_message="Timed out waiting for call to connect",
                call_status=call_status
            )

        # Default success case if we somehow exit the loop
        if call_status == "active":
            if latency_manager:
                latency_manager.mark_user_answered()
                latency_manager.mark_call_started()
            return OutboundCallResult(
                success=True,
                participant_id=response.participant_id,
                call_status=call_status
            )
        else:
            return OutboundCallResult(
                success=False,
                error_message=f"Call ended with status: {call_status}",
                call_status=call_status
            )

    except Exception as e:
        error_message = str(e)
        print(f"Error: {error_message}")
        print(f"Traceback: {traceback.format_exc()}")
        GlobalLogger.error(
            "Failed to create SIP participant for outbound call",
            extra={
                "error": error_message,
                "traceback": traceback.format_exc()
            }
        )
        return OutboundCallResult(
            success=False,
            error_message=error_message
        )
