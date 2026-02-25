from typing import Any, Dict, Optional, Tuple

import requests

from logger import Backend
from shared.utils.vault import get_secret


class SlackService:
    BASE_URL = "https://slack.com/api/"

    def __init__(self, timeout_seconds: float = 10.0) -> None:
        self._timeout_seconds = timeout_seconds

    def _request(
        self,
        method: str,
        endpoint: str,
        token: Optional[str] = None,
        *,
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
    ) -> Tuple[int, Dict[str, Any]]:
        url = f"{self.BASE_URL}{endpoint}"
        headers: Dict[str, str] = {}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if json is not None:
            headers["Content-Type"] = "application/json; charset=utf-8"
        try:
            resp = requests.request(
                method=method.upper(),
                url=url,
                headers=headers or None,
                params=params,
                data=data,
                json=json,
                timeout=self._timeout_seconds,
            )
        except Exception as exc:
            Backend.error(f"Slack request error {method} {endpoint}: {exc}")
            return 0, {"ok": False, "error": "request_exception", "detail": str(exc)}

        try:
            payload = resp.json()
        except Exception:
            payload = {}
        return resp.status_code, payload

    def oauth_access(self, code: str) -> Dict[str, Any]:
        client_id = get_secret("SLACK_CLIENT_ID")
        client_secret = get_secret("SLACK_CLIENT_SECRET")
        redirect_uri = get_secret("SLACK_REDIRECT_URI")
        status, payload = self._request(
            "POST",
            "oauth.v2.access",
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "redirect_uri": redirect_uri,
            },
        )
        Backend.info(f"Slack oauth_access status={status} ok={payload.get('ok')}")
        return payload

    def auth_test(self, bot_token: str) -> Tuple[int, Dict[str, Any]]:
        return self._request("POST", "auth.test", token=bot_token)

    def users_lookup_by_email(self, bot_token: str, email: str) -> Tuple[int, Dict[str, Any]]:
        return self._request(
            "GET",
            "users.lookupByEmail",
            token=bot_token,
            params={"email": email},
        )

    def conversations_open(self, bot_token: str, users: str) -> Tuple[int, Dict[str, Any]]:
        return self._request(
            "POST",
            "conversations.open",
            token=bot_token,
            json={"users": users},
        )

    def conversations_list(
        self,
        bot_token: str,
        *,
        types: str = "public_channel,private_channel,im",
        limit: int = 200,
        cursor: Optional[str] = None,
    ) -> Tuple[int, Dict[str, Any]]:
        params: Dict[str, Any] = {"types": types, "limit": limit}
        if cursor:
            params["cursor"] = cursor
        return self._request("GET", "conversations.list", token=bot_token, params=params)

    def chat_post_message(
        self,
        bot_token: str,
        *,
        channel: str,
        text: str,
        thread_ts: Optional[str] = None,
    ) -> Tuple[int, Dict[str, Any]]:
        payload: Dict[str, Any] = {"channel": channel, "text": text}
        if thread_ts:
            payload["thread_ts"] = thread_ts
        return self._request("POST", "chat.postMessage", token=bot_token, json=payload)


