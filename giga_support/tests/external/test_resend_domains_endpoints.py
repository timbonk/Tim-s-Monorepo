import uuid

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.request import Request

from external.models import Domain, DomainProvider
from external.views import domains as domains_views


TEST_ORG_ID = "11111111-1111-1111-1111-111111111111"
TEST_TEAM_ID = "22222222-2222-2222-2222-222222222222"


@pytest.fixture(autouse=True)
def stub_auth_and_team(monkeypatch):
    for view in (
        domains_views.resend_domains_list,
        domains_views.resend_domains_create,
        domains_views.resend_domain_detail,
        domains_views.resend_domain_delete,
        domains_views.resend_domain_verify,
    ):
        if hasattr(view, "cls"):
            view.cls.permission_classes = []

    class DummyUser:
        """Lightweight stand-in for a propelauth user."""

        def __init__(self, org_id: str, user_id: str):
            self._org_id = org_id
            self.user_id = user_id

    dummy_user = DummyUser(org_id=TEST_ORG_ID, user_id="user1")

    # Ensure Request objects expose propelauth_user so view code can call get_user_org_info.
    monkeypatch.setattr(Request, "propelauth_user", dummy_user, raising=False)

    def fake_get_user_org_info(user):
        # Ignore the actual user object and return fixed org/user ids.
        return {"org_id": TEST_ORG_ID, "user_id": "user1"}

    monkeypatch.setattr(domains_views, "get_user_org_info", fake_get_user_org_info)

    class DummyTeam:
        def __init__(self, team_id: str):
            self.id = team_id

    from django.http import JsonResponse

    DEFAULT_TEAM_ID = "00000000-0000-0000-0000-000000000001"

    def fake_resolve_and_enforce_team(request):
        # Check for X-Team-Id header
        team_id = request.headers.get("X-Team-Id", DEFAULT_TEAM_ID)
        if team_id == "denied":
            return None, JsonResponse(
                {"error": "Access denied for requested team"}, status=403
            )
        if team_id == "none":
            # Simulate user with no team (org-only access)
            return None, None
        return DummyTeam(team_id), None

    monkeypatch.setattr(
        domains_views, "resolve_and_enforce_team", fake_resolve_and_enforce_team
    )


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def resend_service_stub(monkeypatch):
    class StubResendService:
        def __init__(self):
            self.created = []
            self.deleted = []
            self.verified = []
            self.gotten = []

        def create_domain(
            self,
            name: str,
            region: str | None = None,
            custom_return_path: str | None = None,
            capabilities: dict | None = None,
        ):
            self.created.append(
                {
                    "name": name,
                    "region": region,
                    "custom_return_path": custom_return_path,
                    "capabilities": capabilities,
                }
            )
            return {
                "id": "resend-domain-1",
                "name": name,
                "status": "verified",
                "region": region or "us-east-1",
                "records": [{"type": "TXT"}],
                "capabilities": capabilities or {"sending": True},
                "custom_return_path": custom_return_path,
            }

        def get_domain(self, domain_id: str):
            self.gotten.append(domain_id)
            return {
                "id": domain_id,
                "name": "example.com",
                "status": "verified",
                "region": "us-east-1",
                "records": [{"type": "TXT"}],
                "capabilities": {"sending": True},
                "custom_return_path": "send",
            }

        def delete_domain(self, domain_id: str):
            self.deleted.append(domain_id)
            return {}

        def verify_domain(self, domain_id: str):
            self.verified.append(domain_id)
            return {}

    stub = StubResendService()
    monkeypatch.setattr(domains_views, "_resend_service", stub)
    return stub


pytestmark = pytest.mark.django_db


def test_resend_domains_create_success(api_client, resend_service_stub):
    url = reverse("resend_domains_create")
    payload = {
        "name": "example.com",
        "region": "eu-west-1",
        "custom_return_path": "send",
        "capabilities": {"sending": True},
    }

    response = api_client.post(url, payload, format="json")

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "example.com"
    assert data["status"] == "verified"
    assert data["provider"] == DomainProvider.RESEND

    domain = Domain.objects.get(id=data["id"])
    assert str(domain.org_id) == TEST_ORG_ID
    # With header-based team resolution, domains are created with default team
    assert str(domain.team_id) == "00000000-0000-0000-0000-000000000001"
    assert domain.provider_domain_id == "resend-domain-1"
    assert domain.verified_at is not None
    assert domain.last_synced_at is not None

    assert resend_service_stub.created == [
        {
            "name": "example.com",
            "region": "eu-west-1",
            "custom_return_path": "send",
            "capabilities": {"sending": True},
        }
    ]


def test_resend_domains_create_requires_name(api_client, resend_service_stub):
    url = reverse("resend_domains_create")

    response = api_client.post(url, {}, format="json")

    assert response.status_code == 400
    assert response.json()["error"] == "name is required"
    assert Domain.objects.count() == 0
    assert resend_service_stub.created == []


def test_resend_domains_create_handles_service_error(
    api_client, resend_service_stub, monkeypatch
):
    url = reverse("resend_domains_create")

    def _raise(*args, **kwargs):
        raise Exception("boom")

    monkeypatch.setattr(resend_service_stub, "create_domain", _raise)

    response = api_client.post(url, {"name": "example.com"}, format="json")

    assert response.status_code == 500
    assert "Failed to create domain" in response.json()["error"]
    assert Domain.objects.count() == 0


def test_resend_domains_list_org_only_excludes_team_domains(api_client):
    """Test that users with no team only see org-wide domains."""
    Domain.objects.create(
        org_id=TEST_ORG_ID,
        name="org.example.com",
        provider=DomainProvider.RESEND,
        status="verified",
    )
    Domain.objects.create(
        org_id=TEST_ORG_ID,
        team_id=uuid.UUID(TEST_TEAM_ID),
        name="team.example.com",
        provider=DomainProvider.RESEND,
        status="verified",
    )
    Domain.objects.create(
        org_id=TEST_ORG_ID,
        name="deleted.example.com",
        provider=DomainProvider.RESEND,
        status="verified",
        deleted_at=timezone.now(),
    )

    url = reverse("resend_domains_list")
    # Use "none" header to simulate user with no team (org-only access)
    response = api_client.get(url, HTTP_X_TEAM_ID="none")

    assert response.status_code == 200
    data = response.json()
    names = {d["name"] for d in data}
    assert names == {"org.example.com"}


def test_resend_domains_list_with_team_includes_org_and_team(api_client):
    """Test that team context via header returns org-wide + team-specific domains."""
    Domain.objects.create(
        org_id=TEST_ORG_ID,
        name="org.example.com",
        provider=DomainProvider.RESEND,
        status="verified",
    )
    Domain.objects.create(
        org_id=TEST_ORG_ID,
        team_id=uuid.UUID(TEST_TEAM_ID),
        name="team.example.com",
        provider=DomainProvider.RESEND,
        status="verified",
    )
    Domain.objects.create(
        org_id=TEST_ORG_ID,
        team_id=uuid.uuid4(),
        name="other-team.example.com",
        provider=DomainProvider.RESEND,
        status="verified",
    )

    url = reverse("resend_domains_list")
    # Team context via X-Team-Id header
    response = api_client.get(url, HTTP_X_TEAM_ID=TEST_TEAM_ID)

    assert response.status_code == 200
    data = response.json()
    names = {d["name"] for d in data}
    assert names == {"org.example.com", "team.example.com"}


def test_resend_domains_list_uses_team_access_error(api_client):
    url = reverse("resend_domains_list")

    response = api_client.get(url, HTTP_X_TEAM_ID="denied")

    assert response.status_code == 403
    assert response.json()["error"] == "Access denied for requested team"


def test_resend_domain_detail_refreshes_from_resend(api_client, resend_service_stub):
    domain = Domain.objects.create(
        org_id=TEST_ORG_ID,
        name="example.com",
        provider=DomainProvider.RESEND,
        provider_domain_id="resend-domain-1",
        status="not_started",
    )

    url = reverse("resend_domain_detail", args=[str(domain.id)])
    response = api_client.get(url)

    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "example.com"
    assert data["status"] == "verified"

    domain.refresh_from_db()
    assert domain.status == "verified"
    assert domain.verified_at is not None
    assert resend_service_stub.gotten == [domain.provider_domain_id]


def test_resend_domain_detail_not_found_returns_404(api_client):
    unknown_id = uuid.uuid4()
    url = reverse("resend_domain_detail", args=[str(unknown_id)])

    response = api_client.get(url)

    assert response.status_code == 404
    assert response.json()["error"] == "Domain not found"


def test_resend_domain_detail_team_mismatch_returns_404(api_client):
    domain = Domain.objects.create(
        org_id=TEST_ORG_ID,
        name="example.com",
        provider=DomainProvider.RESEND,
        team_id=uuid.uuid4(),
    )

    url = reverse("resend_domain_detail", args=[str(domain.id)])
    response = api_client.get(url, {"team_id": "other-team"})

    assert response.status_code == 404
    assert response.json()["error"] == "Domain not found"


def test_resend_domain_delete_soft_deletes_and_calls_resend(
    api_client, resend_service_stub
):
    domain = Domain.objects.create(
        org_id=TEST_ORG_ID,
        name="example.com",
        provider=DomainProvider.RESEND,
        provider_domain_id="resend-domain-1",
    )

    url = reverse("resend_domain_delete", args=[str(domain.id)])
    response = api_client.delete(url)

    assert response.status_code == 200
    data = response.json()
    assert data["deleted"] is True
    assert "warning" not in data

    domain.refresh_from_db()
    assert domain.deleted_at is not None
    assert resend_service_stub.deleted == [domain.provider_domain_id]


def test_resend_domain_delete_surfaces_upstream_warning(
    api_client, resend_service_stub, monkeypatch
):
    domain = Domain.objects.create(
        org_id=TEST_ORG_ID,
        name="example.com",
        provider=DomainProvider.RESEND,
        provider_domain_id="resend-domain-1",
    )

    def _raise(domain_id: str):
        raise Exception("boom")

    monkeypatch.setattr(resend_service_stub, "delete_domain", _raise)

    url = reverse("resend_domain_delete", args=[str(domain.id)])
    response = api_client.delete(url)

    assert response.status_code == 200
    data = response.json()
    assert data["deleted"] is True
    assert "warning" in data
    assert "failed to delete in Resend" in data["warning"]

    domain.refresh_from_db()
    assert domain.deleted_at is not None


def test_resend_domain_verify_success(api_client, resend_service_stub):
    domain = Domain.objects.create(
        org_id=TEST_ORG_ID,
        name="example.com",
        provider=DomainProvider.RESEND,
        provider_domain_id="resend-domain-1",
        status="pending",
    )

    url = reverse("resend_domain_verify", args=[str(domain.id)])
    response = api_client.post(url)

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "verified"

    domain.refresh_from_db()
    assert domain.status == "verified"
    assert domain.verified_at is not None
    assert resend_service_stub.verified == [domain.provider_domain_id]
    assert resend_service_stub.gotten[-1] == domain.provider_domain_id


def test_resend_domain_verify_not_found_returns_404(api_client):
    url = reverse("resend_domain_verify", args=[str(uuid.uuid4())])

    response = api_client.post(url)

    assert response.status_code == 404
    assert response.json()["error"] == "Domain not found"


def test_resend_domain_verify_handles_service_error(
    api_client, resend_service_stub, monkeypatch
):
    domain = Domain.objects.create(
        org_id=TEST_ORG_ID,
        name="example.com",
        provider=DomainProvider.RESEND,
        provider_domain_id="resend-domain-1",
        status="pending",
    )

    def _raise_verify(domain_id: str):
        raise Exception("boom")

    monkeypatch.setattr(resend_service_stub, "verify_domain", _raise_verify)

    url = reverse("resend_domain_verify", args=[str(domain.id)])
    response = api_client.post(url)

    assert response.status_code == 500
    assert "Failed to verify domain" in response.json()["error"]

    domain.refresh_from_db()
    assert domain.status == "pending"


