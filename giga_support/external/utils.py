import requests
from shared.utils.vault import get_secret

client_id = get_secret("ZENDESK_CLIENT_ID")
client_secret = get_secret("ZENDESK_CLIENT_SECRET")
redirect_uri = get_secret("ZENDESK_REDIRECT_URL")


def exchange_zendesk_code_for_token(subdomain: str, code: str) -> dict:
    """Exchange authorization code for Zendesk access token."""
    token_response = requests.post(
        f"https://{subdomain}.zendesk.com/oauth/tokens",
        data={
            "grant_type": "authorization_code",
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "code": code,
            "scope": (
                "apps:read apps:write triggers:read triggers:write users:read "
                "tickets:read tickets:write webhooks:read webhooks:write organizations:read"
            ),
        },
    )

    if token_response.status_code != 200:
        raise Exception(f"Failed to get access token: {token_response.text}")

    return token_response.json()


def verify_zendesk_token(subdomain: str, access_token: str) -> dict:
    """Verify Zendesk token by fetching user profile."""
    profile_response = requests.get(
        f"https://{subdomain}.zendesk.com/api/v2/users/me.json",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    if profile_response.status_code != 200:
        raise Exception(f"Failed to verify token: {profile_response.text}")

    return profile_response.json()["user"]
