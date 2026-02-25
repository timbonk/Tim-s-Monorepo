import os
import re
import traceback
from typing import Any, Dict

from accounts.models import OrgConfig
from auth.utils import auth
from logger import Backend
from twilio.rest import Client
from twilio.rest.trunking.v1.trunk import TrunkInstance
from shared.utils.vault import get_secret, upload_secret


def _get_parent_twilio_client() -> Client:
    """Create a Twilio client using parent account credentials."""
    account_sid = get_secret("TWILIO_ACCOUNT_SID")
    auth_token = get_secret("TWILIO_AUTH_TOKEN")
    return Client(account_sid, auth_token)


def _get_subaccount_client(account_sid: str, auth_token: str) -> Client:
    """Create a Twilio client scoped to a subaccount using its SID and Auth Token."""
    return Client(account_sid, auth_token)


def _create_subaccount(parent_client: Client, friendly_name: str) -> tuple[str, str]:
    """Create a new subaccount and return (subaccount_sid, auth_token)."""
    sub = parent_client.api.accounts.create(friendly_name=friendly_name)
    return sub.sid, sub.auth_token


def _create_messaging_service(sub_client: Client, friendly_name: str) -> str:
    """Create a Messaging Service in the subaccount and return its SID."""
    agents_base_url = get_secret('AGENTS_BACKEND_URL')
    callback_url = f"{agents_base_url}/v1/external/twilio/inbound"
    svc = sub_client.messaging.v1.services.create(
        friendly_name=friendly_name, use_inbound_webhook_on_number=True,
        inbound_request_url=callback_url,
        inbound_method="POST"
    )
    return svc.sid


def _generate_termination_domain(org_id: str, friendly_name: str) -> str:
    """Generate a deterministic termination domain label for Twilio.

    Rules: letters, digits, '-' only; must end with 'pstn.twilio.com'; keep label short.
    Example: g-dev-acme-inc-1a2b3c.pstn.twilio.com
    """
    # Slugify friendly name
    base = re.sub(r"[^a-z0-9]+", "-", friendly_name.lower())
    base = base.strip("-")
    base = base[:64] if base else "org"
    # Short suffix from org_id
    suffix = re.sub(r"[^a-f0-9]", "", (org_id or ""))[-6:] or "000000"
    label = f"giga-{base}-{suffix}"
    # Ensure label not too long (<= 48 for safety)
    label = label[:48].strip("-")
    return f"{label}.pstn.twilio.com"


def _create_sip_trunk(sub_client: Client, friendly_name: str, domain_name: str) -> str:
    """Create a new Elastic SIP trunk with explicit termination domain and return (trunk_sid, termination_domain)."""
    trunk = sub_client.trunking.v1.trunks.create(
        friendly_name=friendly_name,
        transfer_mode=TrunkInstance.TransferSetting.ENABLE_ALL,
        domain_name=domain_name,
    )
    return trunk.sid


def create_origination_url(
    sub_client: Client, friendly_name: str, trunk_sid: str
) -> None:
    """Create an origination URL for a SIP trunk."""
    sub_client.trunking.v1.trunks(trunk_sid).origination_urls.create(
        enabled=True,
        priority=1,
        weight=1,
        friendly_name=f"{friendly_name} LiveKit Origination",
        sip_url=get_secret("LIVEKIT_SIP_URI"),
    )


def _create_trunk_credential_list(
    sub_client: Client,
    friendly_name: str,
) -> str:
    """Create a SIP Credential List in subaccount.

    Returns the Credential List SID.
    """
    username = f"gigaml{(os.getenv('ENV') or '').lower()}"
    password = get_secret("OUTBOUND_TWILIO_PASSWORD")
    cl = sub_client.sip.credential_lists.create(
        friendly_name=f"{friendly_name} Credentials"
    )
    sub_client.sip.credential_lists(cl.sid).credentials.create(
        username=username, password=password
    )

    return cl.sid


def _get_org_friendly_name(org_id: str) -> str:
    return auth.fetch_org(org_id)["name"]


class TwilioOrgProvisioner:
    """Bootstrapper for per-org Twilio resources with optional secret persistence hook."""

    def bootstrap(
        self,
        *,
        org_config: OrgConfig,
    ) -> Dict[str, Any]:
        with Backend.context(category="twilio-bootstrap", org_id=org_config.org_id):
            Backend.info("Starting org bootstrap")

            # Check if Twilio is already provisioned - skip to avoid creating duplicate subaccounts
            existing_twilio = org_config.twilio_config or {}
            if existing_twilio.get("subaccount_sid"):
                Backend.info(f"Skipping: already has subaccount_sid={existing_twilio.get('subaccount_sid')}")
                return existing_twilio

            try:
                # Compute friendly name from PropelAuth
                friendly_name = _get_org_friendly_name(org_config.org_id) + "-" + (os.getenv("ENV") or "prod")
                Backend.info(f"Resolved org friendly name: {friendly_name}")

                parent_client = _get_parent_twilio_client()
                Backend.info("Initialized parent Twilio client")

                # Create subaccount from scratch
                Backend.info(f"Creating subaccount friendly_name={friendly_name}")
                sub_sid, sub_auth_token = _create_subaccount(parent_client, friendly_name)
                Backend.info(f"Created subaccount subaccount_sid={sub_sid}")

                # Write subaccount auth token to secrets if not provided
                auth_token_secret_name = f"twilio/{org_config.org_id}"
                upload_secret(auth_token_secret_name, sub_auth_token)
                Backend.info(f"Stored auth token in secret: {auth_token_secret_name}")

                # Create subaccount-scoped resources using the fresh token
                sub_client = _get_subaccount_client(sub_sid, sub_auth_token)
                Backend.info("Initialized subaccount client")

                messaging_sid = _create_messaging_service(
                    sub_client, f"{friendly_name} Messaging"
                )
                Backend.info(f"Created messaging service messaging_service_sid={messaging_sid}")

                # Generate a stable termination domain for this org
                termination_domain = _generate_termination_domain(
                    org_config.org_id, friendly_name
                )
                trunk_sid = _create_sip_trunk(
                    sub_client, f"{friendly_name} Trunk", termination_domain
                )
                Backend.info(f"Created SIP trunk trunk_sid={trunk_sid} termination_domain={termination_domain}")

                # Configure origination (SIP -> LiveKit)
                create_origination_url(sub_client, friendly_name, trunk_sid)
                Backend.info(f"Added origination URL to trunk trunk_sid={trunk_sid}")

                cred_list_sid = _create_trunk_credential_list(sub_client, friendly_name)
                sub_client.trunking.v1.trunks(trunk_sid).credentials_lists.create(
                    credential_list_sid=cred_list_sid
                )
                Backend.info(f"Created and attached SIP Credential List cred_list_sid={cred_list_sid}")

                # Persist identifiers
                updated_cfg: Dict[str, Any] = {
                    "friendly_name": friendly_name,
                    "subaccount_sid": sub_sid,
                    "auth_token_secret_name": auth_token_secret_name,
                    "messaging_service_sid": messaging_sid,
                    "sip_trunk_sid": trunk_sid,
                    "termination_domain": termination_domain,
                }

                org_config.twilio_config = updated_cfg
                org_config.save(update_fields=["twilio_config"])
                Backend.info(f"Persisted org twilio_config keys={list(updated_cfg.keys())}")

                result = {
                    "org_id": org_config.org_id,
                    "subaccount_sid": sub_sid,
                    "messaging_service_sid": messaging_sid,
                    "sip_trunk_sid": trunk_sid,
                    "termination_domain": termination_domain,
                    "subaccount_auth_token": sub_auth_token,
                    "auth_token_secret_name": auth_token_secret_name,
                }
                Backend.info("Bootstrap completed successfully")
                return result
            except Exception as exc:  # pylint: disable=broad-except
                Backend.error(f"Bootstrap failed: {exc}")
                raise


def bootstrap_org_twilio(*, org_config: OrgConfig) -> Dict[str, Any]:
    provisioner = TwilioOrgProvisioner()
    return provisioner.bootstrap(
        org_config=org_config,
    )
