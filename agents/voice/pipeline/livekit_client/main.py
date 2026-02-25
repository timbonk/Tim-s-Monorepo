import traceback

from livekit import api
from livekit.agents import JobContext
from livekit.protocol import sip as proto_sip
from tenacity import retry, stop_after_attempt, wait_fixed

from logger import GlobalLogger
from voice.pipeline.livekit_client.outbound import OutboundCallResult, make_outbound_call


class LivekitClient:
    def __init__(self):
        #wrapper over livekit to make it easier
        self.livekit_client = api.LiveKitAPI()

    async def transfer_call(
        self,
        participant_identity: str,
        room_name: str,
        mobile_number: str,
        outbound_trunk_sid: str,
        ctx: JobContext,
        ivr_input: str = ""
    ) -> tuple[bool, str]:
        """Transfers a call by creating a new SIP participant and inviting them to join the room.

        This method creates a new SIP participant for the target phone number and connects them
        to the specified room. It uses the provided outbound trunk for routing the call.

        Args:
            participant_identity (str): The unique identifier of the participant initiating the transfer
            room_name (str): The name of the LiveKit room where the call is taking place
            mobile_number (str): The target phone number to transfer the call to
            outbound_trunk_sid (str): The SIP trunk identifier used for routing the outbound call
            ctx (JobContext): The job context for managing the transfer operation

        Returns:
            Tuple[bool, str]: A tuple containing:
                - bool: True if the transfer was successful, False otherwise
                - str: If successful, returns the new participant ID. If failed, returns the error message
        """
        GlobalLogger.info(f"Creating SIP participant for transfer to {mobile_number}")

        #make an outbound call to the transfer target
        result: OutboundCallResult = await make_outbound_call(
            mobile_number=mobile_number,
            outbound_trunk_sid=outbound_trunk_sid,
            room_name=room_name,
            participant_identity=participant_identity,
            ctx=ctx,
            livekit_client=self.livekit_client,
            dtmf=ivr_input
        )

        if result.success:
            GlobalLogger.info("Transfer successful")
            return True, result.participant_id
        else:
            GlobalLogger.info(f"Transfer failed: {result.error_message}")
            return False, result.error_message

    async def transfer_call_sip_refer(
            self, participant_identity: str, room_name: str, mobile_number: str):
        """Transfers a call using the SIP REFER method.

        This method performs a SIP REFER-based call transfer, which is a standard SIP protocol
        mechanism for redirecting an existing call to a new destination.

        Args:
            participant_identity (str): The unique identifier of the participant to be transferred
            room_name (str): The name of the LiveKit room where the call is taking place
            mobile_number (str): The target endpoint - either a phone number (E.164 format) or a SIP URI (sip:user@domain)

        Raises:
            RuntimeError: If the transfer operation fails for any reason

        Note:
            Phone numbers will be automatically prefixed with 'tel:'. SIP URIs are used as-is.
        """
        GlobalLogger.info(f"Transferring call to {mobile_number}")
        try:
            # Support both SIP URIs and phone numbers
            # SIP URIs start with "sip:" and are used directly
            # Phone numbers get prefixed with "tel:"
            transfer_to = mobile_number if mobile_number.startswith("sip:") else f"tel:{mobile_number}"

            # Create transfer request
            transfer_request = proto_sip.TransferSIPParticipantRequest(
                participant_identity=participant_identity,
                room_name=room_name,
                transfer_to=transfer_to,
                play_dialtone=True
            )

            # Perform transfer
            GlobalLogger.info(
                "Performing transfer",
                extra={
                    "transfer_request": repr(transfer_request)
                }
            )
            response = await self.livekit_client.sip.transfer_sip_participant(transfer_request)
            GlobalLogger.info(
                "Transfer response",
                extra={
                    "response": str(response)
                }
            )

        except Exception as e:
            GlobalLogger.error(
                "Failed to transfer call",
                extra={
                    "error": str(e),
                    "traceback": traceback.format_exc(),
                    "transfer_request": str(transfer_request)
                }
            )
            raise RuntimeError(f"Failed to transfer call: {e!s}") from e

    @retry(stop=stop_after_attempt(2), wait=wait_fixed(0.25), reraise=True)
    async def delete_room(
        self,
        room_name: str,
    ) -> bool:
        GlobalLogger.info(f"Deleting room: {room_name}")
        try:
            await self.livekit_client.room.delete_room(api.DeleteRoomRequest(
                room=room_name
            ))
            return True
        except Exception as e:
            GlobalLogger.error(
                "Failed to delete room",
                extra={
                    "error": str(e),
                    "traceback": traceback.format_exc()
                }
            )
            return False
