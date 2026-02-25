import os
import traceback
from typing import Any

import aiohttp
from shared.utils.http_client import HTTPClientManager
from shared.utils.vault import get_secret

from communication_manager.types import Environment
from logger import GlobalLogger
from utils.cache import (
    AGENT_DETAILS_PREFIX,
    AGENT_DETAILS_TTL,
    MEMORIES_PREFIX,
    MEMORIES_TTL,
    SIP_TRUNK_PREFIX,
    SIP_TRUNK_TTL,
    SLACK_ROUTE_PREFIX,
    SLACK_ROUTE_TTL,
    TEAM_SECRETS_PREFIX,
    TEAM_SECRETS_TTL,
    TWILIO_SMS_CONFIG_PREFIX,
    TWILIO_SMS_CONFIG_TTL,
    WEBHOOK_CONFIG_PREFIX,
    WEBHOOK_CONFIG_TTL,
    WHITELISTED_IPS_PREFIX,
    WHITELISTED_IPS_TTL,
    cacheable,
)

_GIGA_SUPPORT_URL = get_secret("POLICY_BACKEND_URL")
_GET_AGENT_URL = f"{_GIGA_SUPPORT_URL}/agents/get_agent_no_auth"
_GET_WEBHOOK_CONFIGS_URL = f"{_GIGA_SUPPORT_URL}/integrations/get_all_webhook_configs"
_GET_OUTBOUND_TRUNK_URL = f"{_GIGA_SUPPORT_URL}/agents/get_outbound_trunk_id"
_GET_MEMORIES_URL = f"{_GIGA_SUPPORT_URL}/accounts/fetch_memories"
_RESOLVE_SLACK_ROUTE_URL = f"{_GIGA_SUPPORT_URL}/external/slack/resolve_route"
_GET_ROLLING_PHONE_NUMBERS_URL = f"{_GIGA_SUPPORT_URL}/agents/get_rolling_mobile_number"
_GET_MOBILE_NUMBERS_URL = f"{_GIGA_SUPPORT_URL}/agents/get_mobile_numbers"
_GET_WHITELISTED_IPS_URL = f"{_GIGA_SUPPORT_URL}/accounts/get_whitelisted_ips"
_GET_TWILIO_CONFIG_URL = f"{_GIGA_SUPPORT_URL}/agents/get_twilio_config"
_RESOLVE_ALL_SECRETS_URL = f"{_GIGA_SUPPORT_URL}/secrets/internal/resolve_all"

# Default timeout for requests
_DEFAULT_TIMEOUT = aiohttp.ClientTimeout(total=10)
_SHORT_TIMEOUT = aiohttp.ClientTimeout(total=5)


class GigaSupportClient:
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {get_secret('BACKEND_AGENTS_API_KEY')}",
    }
    is_local = os.environ.get("ENV") == "local"

    @classmethod
    @cacheable(
        lambda agent_id=None,
        agent_template_id=None,
        mobile_number=None,
        email_address=None,
        experiment_id=None,
        channel=None,
        **_: (
            None
            if not any([agent_id, agent_template_id, mobile_number, email_address, experiment_id])
            else f"{AGENT_DETAILS_PREFIX}{agent_id or agent_template_id or mobile_number or email_address or experiment_id}:{(channel or 'default').lower()}"
        ),
        ttl=AGENT_DETAILS_TTL,
        backup_only=True,
    )
    async def get_agent_details(
        cls,
        agent_id: str | None = None,
        agent_template_id: str | None = None,
        mobile_number: str | None = None,
        email_address: str | None = None,
        experiment_id: str | None = None,
        org_id: str | None = None,
        channel: str | None = None,
    ) -> dict[str, Any]:
        if (
            not mobile_number
            and not email_address
            and not agent_id
            and not agent_template_id
            and not experiment_id
        ):
            raise ValueError(
                "Either mobile_number, email_address, agent_id, agent_template_id, or experiment_id must be provided"
            )

        session = await HTTPClientManager.get_session()
        body = {
            k: v
            for k, v in {
                "mobile_number": mobile_number,
                "email_address": email_address,
                "agent_id": agent_id,
                "agent_template_id": agent_template_id,
                "experiment_id": experiment_id,
                "org_id": org_id,
                "channel": channel,
            }.items()
            if v is not None
        }

        async with session.post(
            _GET_AGENT_URL, json=body, headers=cls.headers, timeout=_DEFAULT_TIMEOUT
        ) as response:
            response.raise_for_status()
            return await response.json()

    @classmethod
    @cacheable(
        lambda org_id, **_: f"{WEBHOOK_CONFIG_PREFIX}{org_id}",
        ttl=WEBHOOK_CONFIG_TTL,
    )
    async def get_webhook_config(cls, org_id: str) -> dict[str, Any]:
        env = os.environ.get("ENV")
        env = Environment.DEV if env in ["local", "dev"] else Environment.PROD

        session = await HTTPClientManager.get_session()
        body = {"org_id": org_id, "environment": env}
        async with session.get(
            _GET_WEBHOOK_CONFIGS_URL, params=body, headers=cls.headers, timeout=_DEFAULT_TIMEOUT
        ) as response:
            response.raise_for_status()
            return await response.json()

    @classmethod
    @cacheable(
        lambda from_number, org_id, **_: f"{SIP_TRUNK_PREFIX}{from_number}",
        ttl=SIP_TRUNK_TTL,
    )
    async def get_sip_trunk_details(cls, from_number: str, org_id: str) -> str:
        env = os.environ.get("ENV")
        env = Environment.DEV if env in ["local", "dev"] else Environment.PROD

        session = await HTTPClientManager.get_session()
        body = {"from_number": from_number, "environment": env, "org_id": org_id}

        async with session.post(
            _GET_OUTBOUND_TRUNK_URL, json=body, headers=cls.headers, timeout=_DEFAULT_TIMEOUT
        ) as response:
            response.raise_for_status()
            response_json = await response.json()
            return response_json["outbound_trunk_sid"]

    @classmethod
    @cacheable(
        lambda end_user_id, org_id, agent_id=None, **_: (
            None
            if end_user_id is None
            else f"{MEMORIES_PREFIX}{end_user_id}:{org_id}{f':{agent_id}' if agent_id else ''}"
        ),
        ttl=MEMORIES_TTL,
        raise_on_error=False,
        default_value={},
    )
    async def get_memory(
        cls, end_user_id: str | None, org_id: str, agent_id: str | None = None
    ) -> dict[str, Any]:
        """Get memories for a specific end_user_id (phone number for voice agents)"""
        env = os.environ.get("ENV")
        env = Environment.DEV if env in ["local", "dev"] else Environment.PROD

        if not end_user_id:
            GlobalLogger.info("No end_user_id provided, returning empty memories")
            return {}

        session = await HTTPClientManager.get_session()
        body = {"end_user_id": end_user_id, "org_id": org_id, "agent_id": agent_id}

        async with session.post(
            _GET_MEMORIES_URL, json=body, headers=cls.headers, timeout=_DEFAULT_TIMEOUT
        ) as response:
            response.raise_for_status()
            response_json = await response.json()
            GlobalLogger.info(f"Memories fetched: {response_json}")
            return response_json

    @classmethod
    async def get_rolling_phone_number(
        cls,
        org_id: str,
        provider: str | None = None,
        agent_id: str | None = None,
        agent_template_id: str | None = None,
    ) -> list[str]:
        """Get a list of rolling phone numbers for the org in round-robin fashion"""
        try:
            session = await HTTPClientManager.get_session()
            body = {"org_id": org_id}
            if provider:
                body["provider"] = provider
            if agent_id:
                body["agent_id"] = agent_id
            if agent_template_id:
                body["agent_template_id"] = agent_template_id

            async with session.post(
                _GET_ROLLING_PHONE_NUMBERS_URL, json=body, headers=cls.headers, timeout=_SHORT_TIMEOUT
            ) as response:
                response.raise_for_status()
                response_json = await response.json()
                raw_numbers = response_json.get("numbers", [])
                phone_numbers: list[str] = [n.get("number") for n in raw_numbers]
                GlobalLogger.info(
                    f"Rolling phone numbers fetched: {phone_numbers}"
                    + (f" for agent_id={agent_id}" if agent_id else "")
                    + (f" for agent_template_id={agent_template_id}" if agent_template_id else "")
                )
                return phone_numbers

        except Exception as e:
            GlobalLogger.error(
                f"Error fetching rolling phone numbers: {e!s}, traceback: {traceback.format_exc()}"
            )
            raise RuntimeError(f"Failed to fetch rolling phone numbers: {e!s}") from e

    @classmethod
    @cacheable(
        lambda org_id, **_: f"{WHITELISTED_IPS_PREFIX}{org_id}",
        ttl=WHITELISTED_IPS_TTL,
        raise_on_error=False,
        default_value=(False, []),
    )
    async def get_whitelisted_ips(cls, org_id: str) -> tuple[bool, list[str]]:
        """Return (enabled flag, list of whitelisted IPs). If enabled is False, list will be empty."""
        session = await HTTPClientManager.get_session()
        params = {"org_id": org_id}
        async with session.get(
            _GET_WHITELISTED_IPS_URL,
            params=params,
            headers=cls.headers,
            timeout=_SHORT_TIMEOUT,
        ) as response:
            response.raise_for_status()
            data = await response.json()
            enabled = data.get("enabled", False)
            ips: list[str] = data.get("whitelisted_ips", []) if enabled else []
            return enabled, ips

    @classmethod
    @cacheable(
        lambda team_id, channel_id, **_: f"{SLACK_ROUTE_PREFIX}{team_id}:{channel_id}",
        ttl=SLACK_ROUTE_TTL,
        raise_on_error=True,
    )
    async def resolve_slack_route(
        cls,
        team_id: str,
        channel_id: str,
    ) -> dict[str, Any]:
        """Resolve Slack route and bot token for a team/channel.

        Returns a dict with keys: org_id, team_id, channel_id, bot_access_token,
        bot_user_id, agent_template_id, effective_agent_id
        """
        session = await HTTPClientManager.get_session()
        async with session.post(
            _RESOLVE_SLACK_ROUTE_URL,
            json={"team_id": team_id, "channel_id": channel_id},
            headers=cls.headers,
            timeout=_DEFAULT_TIMEOUT,
        ) as response:
            if response.status == 404:
                raise Exception("Route not found")
            response.raise_for_status()
            data = await response.json()
            return data

    @classmethod
    @cacheable(
        lambda org_id=None, phone_number=None, **_: (
            f"{TWILIO_SMS_CONFIG_PREFIX}{org_id}" if org_id
            else f"{TWILIO_SMS_CONFIG_PREFIX}phone:{phone_number}" if phone_number
            else None
        ),
        ttl=TWILIO_SMS_CONFIG_TTL,
    )
    async def get_twilio_config(cls, org_id: str | None = None, phone_number: str | None = None) -> dict:
        """Return Twilio config for the org. Can use org_id or phone_number. Response includes org_id when resolved via phone_number."""
        if not org_id and not phone_number:
            raise ValueError("Either org_id or phone_number must be provided")

        session = await HTTPClientManager.get_session()
        # Build request body based on which parameter is provided
        if org_id:
            body = {"org_id": org_id}
        else:
            body = {"phone_number": phone_number}

        async with session.post(
            _GET_TWILIO_CONFIG_URL,
            json=body,
            headers=cls.headers,
            timeout=_SHORT_TIMEOUT,
        ) as response:
            response.raise_for_status()
            return await response.json()

    @classmethod
    @cacheable(
        # Use "__all__" which cannot be a valid secret name (must start with letter)
        # to avoid cache collision with resolve_team_secret(team_id, secret_name="all")
        lambda team_id, **_: f"{TEAM_SECRETS_PREFIX}{team_id}:__all__",
        ttl=TEAM_SECRETS_TTL,
    )
    async def resolve_all_team_secrets(cls, team_id: str) -> dict[str, str]:
        """Get all active secrets with values for a team.

        Args:
            team_id: The team ID

        Returns:
            Dict mapping secret names to their values
        """
        session = await HTTPClientManager.get_session()
        async with session.post(
            _RESOLVE_ALL_SECRETS_URL,
            json={"team_id": team_id},
            headers=cls.headers,
            timeout=_SHORT_TIMEOUT,
        ) as response:
            if response.status == 404:
                return {}
            response.raise_for_status()
            data = await response.json()
            return data.get("secrets", {})
