import asyncio
import os

from accounts.models import OrgConfig
from livekit import api
from livekit.protocol.sip import (
    CreateSIPInboundTrunkRequest,
    CreateSIPOutboundTrunkRequest,
    DeleteSIPTrunkRequest,
    SIPInboundTrunkInfo,
    SIPOutboundTrunkInfo,
)
from logger import Backend
from shared.utils.vault import get_secret

from agents.types import PhoneNumberProvider

os.environ['LIVEKIT_API_KEY'] = get_secret("LIVEKIT_API_KEY")
os.environ['LIVEKIT_API_SECRET'] = get_secret("LIVEKIT_API_SECRET")
os.environ['LIVEKIT_URL'] = get_secret("LIVEKIT_URL")

async def create_sip_trunks(id: str, org_config: OrgConfig, numbers: list[str], provider: str):
    livekit_api = api.LiveKitAPI()
    Backend.info(f"[LiveKit] Creating SIP trunks agent_id={id} provider={provider} numbers={numbers}")
    try:
        # Create inbound trunk
        inbound_trunk = SIPInboundTrunkInfo(
            name = f"Agent {id} SIP inbound trunk",
            numbers = numbers,
        )
        inbound_request = CreateSIPInboundTrunkRequest(trunk=inbound_trunk)
        final_inbound_trunk: SIPInboundTrunkInfo = await livekit_api.sip.create_sip_inbound_trunk(inbound_request)
        Backend.info(f"[LiveKit] Created inbound SIP trunk inbound_sip_trunk_id={final_inbound_trunk.sip_trunk_id}")
        
        outbound_trunk_id = None
        provider_lower = provider.lower() if isinstance(provider, str) else str(provider).lower()
        if provider_lower == PhoneNumberProvider.TELNYX:
            # Create outbound trunk for Telnyx
            outbound_trunk = SIPOutboundTrunkInfo(
                name = f"Agent {id} SIP outbound trunk",
                address = "sip.telnyx.com",
                numbers = numbers,
                auth_username = f"gigaml{os.getenv('ENV')}",
                auth_password = get_secret("OUTBOUND_TELNYX_PASSWORD")
            )
            outbound_request = CreateSIPOutboundTrunkRequest(trunk=outbound_trunk)
            final_outbound_trunk = await livekit_api.sip.create_sip_outbound_trunk(outbound_request)
            outbound_trunk_id = final_outbound_trunk.sip_trunk_id
            Backend.info(f"[LiveKit] Created Telnyx outbound SIP trunk outbound_sip_trunk_id={outbound_trunk_id}")
        elif provider_lower == PhoneNumberProvider.TWILIO:
            # Prefer per-org Twilio termination domain if available
            address = f"gigaml-{os.getenv('ENV')}.pstn.twilio.com"
            if org_config and getattr(org_config, "twilio_config", None):
                term = org_config.twilio_config.get("termination_domain")
                if term:
                    address = term
            Backend.info(f"[LiveKit] Using Twilio termination address address={address}")
            outbound_trunk = SIPOutboundTrunkInfo(
                name = f"Agent {id} SIP outbound trunk",
                address = address,
                numbers = numbers,
                auth_username = f"gigaml{os.getenv('ENV')}",
                auth_password = get_secret("OUTBOUND_TWILIO_PASSWORD")
            )
            outbound_request = CreateSIPOutboundTrunkRequest(trunk=outbound_trunk)
            final_outbound_trunk = await livekit_api.sip.create_sip_outbound_trunk(outbound_request)
            outbound_trunk_id = final_outbound_trunk.sip_trunk_id
            Backend.info(f"[LiveKit] Created Twilio outbound SIP trunk outbound_sip_trunk_id={outbound_trunk_id}")
        Backend.info(f"[LiveKit] Finished creating SIP trunks inbound_sip_trunk_id={final_inbound_trunk.sip_trunk_id} outbound_sip_trunk_id={outbound_trunk_id}")
        return final_inbound_trunk.sip_trunk_id, outbound_trunk_id
    except Exception as e:
        Backend.error(f"[LiveKit] Failed to create SIP trunks error={str(e)}")
        raise
    finally:
        try:
            await livekit_api.aclose()
        except Exception as e:
            Backend.warning(f"[LiveKit] Failed to close LiveKitAPI after create_sip_trunks error={str(e)}")

async def delete_sip_trunks(inbound_sid: str, outbound_sid: str = None):
    livekit_api = api.LiveKitAPI()
    Backend.info(f"[LiveKit] Deleting SIP trunks inbound_sid={inbound_sid} outbound_sid={outbound_sid}")
    try:
        # Delete inbound trunk if it exists, in case of whatsapp number deletion, the inbound trunk can be inexistent
        if inbound_sid:
            inbound_request = DeleteSIPTrunkRequest(sip_trunk_id = inbound_sid)
            await livekit_api.sip.delete_sip_trunk(inbound_request)
            Backend.info(f"[LiveKit] Deleted inbound SIP trunk inbound_sid={inbound_sid}")

        # Delete outbound trunk if it exists
        if outbound_sid:
            outbound_request = DeleteSIPTrunkRequest(sip_trunk_id = outbound_sid)
            await livekit_api.sip.delete_sip_trunk(outbound_request)
            Backend.info(f"[LiveKit] Deleted outbound SIP trunk outbound_sid={outbound_sid}")
    except Exception as e:
        Backend.error(f"[LiveKit] Failed to delete SIP trunks error={str(e)}")
        raise
    finally:
        try:
            await livekit_api.aclose()
        except Exception as e:
            Backend.warning(f"[LiveKit] Failed to close LiveKitAPI after delete_sip_trunks error={str(e)}")

def create_sip_trunks_for_agent(agent_id: str, org_config: OrgConfig, mobile_number: str, provider: str):
    numbers = [mobile_number]
    inbound_trunk_id, outbound_trunk_id = asyncio.run(create_sip_trunks(agent_id, org_config, numbers, provider))
    return inbound_trunk_id, outbound_trunk_id

def delete_sip_trunks_for_agent(inbound_sid: str, outbound_sid: str = None):
    asyncio.run(delete_sip_trunks(inbound_sid, outbound_sid))


async def update_outbound_trunk_address(trunk_id: str, new_address: str):
    """
    Update the address of an existing outbound SIP trunk.
    
    Uses LiveKit's update_outbound_trunk_fields API to change only the address,
    keeping auth credentials unchanged.
    
    Args:
        trunk_id: The SIP trunk ID to update
        new_address: The new termination domain (e.g., 'giga-prod-acme-1a2b3c.pstn.twilio.com')
    """
    livekit_api = api.LiveKitAPI()
    Backend.info(f"[LiveKit] Updating outbound trunk address trunk_id={trunk_id} new_address={new_address}")
    try:
        await livekit_api.sip.update_outbound_trunk_fields(
            trunk_id=trunk_id,
            address=new_address
        )
        Backend.info(f"[LiveKit] Successfully updated outbound trunk address trunk_id={trunk_id}")
    except Exception as e:
        Backend.error(f"[LiveKit] Failed to update outbound trunk address trunk_id={trunk_id} error={str(e)}")
        raise
    finally:
        try:
            await livekit_api.aclose()
        except Exception as e:
            Backend.warning(f"[LiveKit] Failed to close LiveKitAPI after update_outbound_trunk_address error={str(e)}")


def update_outbound_trunk_address_sync(trunk_id: str, new_address: str):
    """Synchronous wrapper for update_outbound_trunk_address."""
    asyncio.run(update_outbound_trunk_address(trunk_id, new_address))


async def get_outbound_trunk_info(trunk_id: str) -> SIPOutboundTrunkInfo | None:
    """
    Get info for an outbound SIP trunk by ID.
    
    Returns None if trunk not found.
    """
    from livekit.protocol.sip import ListSIPOutboundTrunkRequest
    
    livekit_api = api.LiveKitAPI()
    try:
        # List all trunks and filter by ID (LiveKit doesn't have a get-by-id)
        request = ListSIPOutboundTrunkRequest(trunk_ids=[trunk_id])
        response = await livekit_api.sip.list_outbound_trunk(request)
        
        for trunk in response.items:
            if trunk.sip_trunk_id == trunk_id:
                return trunk
        return None
    except Exception as e:
        Backend.error(f"[LiveKit] Failed to get outbound trunk info trunk_id={trunk_id} error={str(e)}")
        return None
    finally:
        try:
            await livekit_api.aclose()
        except Exception:
            pass


def get_outbound_trunk_info_sync(trunk_id: str) -> SIPOutboundTrunkInfo | None:
    """Synchronous wrapper for get_outbound_trunk_info."""
    return asyncio.run(get_outbound_trunk_info(trunk_id))