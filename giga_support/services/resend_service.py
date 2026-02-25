import resend
from typing import Any, Dict, Optional

from shared.utils.vault import get_secret
from logger import Backend


class ResendService:
    """Thin wrapper around Resend domain APIs."""

    def __init__(self) -> None:
        self.api_key = get_secret("RESEND_API_KEY")
        resend.api_key = self.api_key

    def create_domain(
        self,
        name: str,
        region: Optional[str] = None,
        custom_return_path: Optional[str] = None,
        capabilities: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        params: Dict[str, Any] = {"name": name}
        if region:
            params["region"] = region
        if custom_return_path:
            params["custom_return_path"] = custom_return_path
        if capabilities:
            params["capabilities"] = capabilities
        Backend.info(f"[Resend] Creating domain name={name} region={params.get('region')}")
        return resend.Domains.create(params)

    def get_domain(self, domain_id: str) -> Dict[str, Any]:
        Backend.info(f"[Resend] Retrieving domain id={domain_id}")
        return resend.Domains.get(domain_id)

    def list_domains(self, limit: Optional[int] = None) -> Dict[str, Any]:
        params = {"limit": limit} if limit else {}
        Backend.info(f"[Resend] Listing domains limit={limit}")
        return resend.Domains.list(params) if params else resend.Domains.list()

    def verify_domain(self, domain_id: str) -> Dict[str, Any]:
        Backend.info(f"[Resend] Verifying domain id={domain_id}")
        return resend.Domains.verify(domain_id)

    def delete_domain(self, domain_id: str) -> Dict[str, Any]:
        Backend.info(f"[Resend] Deleting domain id={domain_id}")
        # Resend Python SDK uses `remove` for deleting domains
        return resend.Domains.remove(domain_id)

    def get_email(self, email_id: str) -> Dict[str, Any]:
        """Fetch full email content including body, cc, bcc."""
        Backend.info(f"[Resend] Retrieving email id={email_id}")
        return resend.Emails.get(email_id)
