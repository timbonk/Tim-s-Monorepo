import json
import uuid

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from analytics.models import Insight
from analytics.serializers import INSIGHT_LIST_MODEL_FIELDS
from services.types import TicketMedium, RunPeriod

DEFAULT_TEAM_ID = "00000000-0000-0000-0000-000000000001"


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture(autouse=True)
def stub_auth(monkeypatch):
    """Stub auth + team resolution so list endpoint treats requests as authenticated."""
    from analytics import insight_views
    from auth import utils as auth_utils
    from accounts import permissions as account_permissions
    from rest_framework.permissions import BasePermission

    def fake_get_user_org_info(user):
        return {"org_id": "org1", "user_id": "user1", "is_write_access": True}

    monkeypatch.setattr(insight_views, "get_user_org_info", fake_get_user_org_info)

    class AllowAll(BasePermission):
        def has_permission(self, request, view):
            return True

    class MockAuth:
        IsUserAuthenticated = AllowAll

    monkeypatch.setattr(auth_utils, "auth", MockAuth())
    monkeypatch.setattr(insight_views, "auth", MockAuth())

    class DummyTeam:
        def __init__(self, team_id=DEFAULT_TEAM_ID):
            self.id = team_id

    def fake_resolve_and_enforce_team(request):
        request.user_org_info = {"org_id": "org1", "user_id": "user1", "is_write_access": True}
        return DummyTeam(DEFAULT_TEAM_ID), None

    # Patch where it's imported (permissions module uses it in HasValidTeamAccess)
    monkeypatch.setattr(account_permissions, "resolve_and_enforce_team", fake_resolve_and_enforce_team)


@pytest.mark.django_db
def test_list_org_insights_returns_lightweight_payload(api_client, make_team):
    """List endpoint should omit runs/items and only include whitelisted fields."""

    team = make_team(org_id="org1", id=uuid.UUID(DEFAULT_TEAM_ID))

    insight = Insight.objects.create(
        org_id="org1",
        team=team,
        name="Churn",
        description="Reduce churn",
        ticket_medium=TicketMedium.CHAT.value,
        sample_size=500,
        run_period=RunPeriod.DAILY.value,
        ticket_filter_config={"foo": "bar"},
        cluster_config={"method": "hdbscan"},
        is_active=True,
        objective="Find churn drivers",
        summarization_prompt="Summarize",
        agent_template_id="tmpl_1",
        improvement_direction="decrease",
    )

    url = reverse("list_org_insights")
    resp = api_client.post(
        url,
        data=json.dumps({"ticket_medium": TicketMedium.CHAT.value}),
        content_type="application/json",
    )

    assert resp.status_code == 200
    body = resp.json()
    assert set(body.keys()) == {"insights"}
    assert len(body["insights"]) == 1

    payload = body["insights"][0]

    # Ensure required fields present (derived from serializer's source of truth)
    # is_amazon_connect is a computed field added by the serializer
    expected_keys = set(INSIGHT_LIST_MODEL_FIELDS) | {'is_amazon_connect'}
    assert set(payload.keys()) == expected_keys

    # Sanity: confirm values match what we stored
    assert payload["name"] == "Churn"
    assert payload["ticket_medium"] == TicketMedium.CHAT.value


@pytest.mark.django_db
def test_list_org_insights_payload_size_small(api_client, make_team, monkeypatch):
    """Guardrail: response should stay well under 200KB for typical list."""

    team = make_team(org_id="org1", id=uuid.UUID(DEFAULT_TEAM_ID))

    # Create multiple insights but no runs/items should be serialized
    for i in range(10):
        Insight.objects.create(
            org_id="org1",
            team=team,
            name=f"Insight {i}",
            description="Desc",
            ticket_medium=TicketMedium.CHAT.value,
            sample_size=100,
            run_period=RunPeriod.DAILY.value,
            ticket_filter_config={},
            cluster_config={},
            is_active=True,
            objective="Obj",
            summarization_prompt="Prompt",
            agent_template_id=None,
            improvement_direction="decrease",
        )

    url = reverse("list_org_insights")
    resp = api_client.post(
        url,
        data=json.dumps({"ticket_medium": TicketMedium.CHAT.value}),
        content_type="application/json",
    )

    assert resp.status_code == 200
    raw = resp.content
    # 200KB guardrail (plenty of headroom; current payload should be ~tens of KB)
    assert len(raw) < 200_000
