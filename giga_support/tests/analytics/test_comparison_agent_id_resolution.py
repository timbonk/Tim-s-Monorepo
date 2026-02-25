"""Test that experiment comparison keeps version-based filtering semantics."""

import json
from unittest.mock import MagicMock, patch

import pytest
from analytics.models import DashboardChart, DashboardView
from analytics.types import DashboardChartType
from rest_framework.test import APIClient
from services.types import TicketMedium

ORG_ID = "test-org-comparison"


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture(autouse=True)
def stub_auth(monkeypatch):
    """Bypass all auth and inject user_org_info on every request."""
    from analytics import views as analytics_views
    from rest_framework.permissions import BasePermission

    # Permission that injects user_org_info (mimicking what HasValidTeamAccess does)
    class AllowAndInject(BasePermission):
        def has_permission(self, request, view):
            from accounts.models import Team

            request.user_org_info = {"org_id": ORG_ID, "user_id": "user1"}
            request.resolved_team = Team.objects.filter(
                org_id=ORG_ID, is_default=True
            ).first()
            return True

    # Replace permission classes via monkeypatch so they're restored after each test
    monkeypatch.setattr(
        analytics_views.get_dashboard_view_with_data.cls,
        "permission_classes",
        [AllowAndInject],
    )


@pytest.fixture
def template_with_agents(make_template, make_agent):
    """Create a template with version 2 and version 11 (the collision pair)."""
    template = make_template(org_id=ORG_ID, name="Comparison Test Agent")
    v2 = make_agent(template, version=2)  # old decimal 1.1
    v11 = make_agent(template, version=11)  # old decimal 2.0
    return template, v2, v11


@pytest.fixture
def dashboard_with_chart(template_with_agents):
    """Create a minimal dashboard view with one chart."""
    template, v2, v11 = template_with_agents

    view = DashboardView.objects.create(
        name="Test View",
        org_id=ORG_ID,
        ticket_medium=TicketMedium.CHAT.value,
        team=template.team,
    )
    chart = DashboardChart.objects.create(
        title="Test Chart",
        chart_type=DashboardChartType.BAR.value,
        metric_types=["total"],
        position_x=0,
        position_y=0,
        width=6,
        height=5,
        view=view,
    )
    return view, chart, template, v2, v11


@pytest.mark.django_db(transaction=True)
def test_comparison_uses_version_filter_even_with_template(
    api_client, dashboard_with_chart
):
    """When comparing 2 versions, charts_service should receive version filters."""
    view, chart, template, _, _ = dashboard_with_chart

    # Track what filter_params charts_service receives
    captured_filters = []

    def fake_get_chat_chart_tickets(org_id, chart, filter_params, team_id=None):
        captured_filters.append(filter_params)
        return {"data": {"chart_data": [], "metrics": []}}

    with patch("analytics.views.charts_service") as mock_charts:
        mock_charts.get_chat_chart_tickets = MagicMock(
            side_effect=fake_get_chat_chart_tickets
        )

        response = api_client.post(
            "/analytics/get_dashboard_view_with_data",
            data=json.dumps(
                {
                    "view_id": view.id,
                    "filter": {
                        "ticket_medium": "chat",
                        "agent_versions": [2, 11],
                        "selected_agent_template_id": template.id,
                        "time_range": {
                            "start_time": 1700000000000,
                            "end_time": 1700100000000,
                        },
                    },
                }
            ),
            content_type="application/json",
        )

    assert response.status_code == 200, f"Response: {response.content.decode()}"

    # Should have been called twice: once for main, once for comparison
    assert len(captured_filters) == 2, (
        f"Expected 2 chart queries (main + comparison), got {len(captured_filters)}"
    )

    main_filter = captured_filters[0]
    comparison_filter = captured_filters[1]

    assert main_filter.agent_versions == [2], (
        f"Main comparison should use agent_versions=[2], got {main_filter.agent_versions}"
    )
    assert comparison_filter.agent_versions == [11], (
        f"Comparison should use agent_versions=[11], got {comparison_filter.agent_versions}"
    )


@pytest.mark.django_db(transaction=True)
def test_comparison_fallback_without_template_id(api_client, dashboard_with_chart):
    """Without selected_agent_template_id, comparison falls back to version-based filtering."""
    view, chart, template, _, _ = dashboard_with_chart

    captured_filters = []

    def fake_get_chat_chart_tickets(org_id, chart, filter_params, team_id=None):
        captured_filters.append(filter_params)
        return {"data": {"chart_data": [], "metrics": []}}

    with patch("analytics.views.charts_service") as mock_charts:
        mock_charts.get_chat_chart_tickets = MagicMock(
            side_effect=fake_get_chat_chart_tickets
        )

        response = api_client.post(
            "/analytics/get_dashboard_view_with_data",
            data=json.dumps(
                {
                    "view_id": view.id,
                    "filter": {
                        "ticket_medium": "chat",
                        "agent_versions": [2, 11],
                        # NO selected_agent_template_id
                        "time_range": {
                            "start_time": 1700000000000,
                            "end_time": 1700100000000,
                        },
                    },
                }
            ),
            content_type="application/json",
        )

    assert response.status_code == 200, f"Response: {response.content.decode()}"

    # Should still get 2 calls (main + comparison), but using agent_versions
    assert len(captured_filters) == 2

    main_filter = captured_filters[0]
    comparison_filter = captured_filters[1]

    # Without template_id, should fall back to agent_versions (not agent_ids)
    assert main_filter.agent_versions == [2], (
        f"Fallback main should use agent_versions=[2], got {main_filter.agent_versions}"
    )
    assert not main_filter.agent_ids, (
        f"Fallback should NOT have agent_ids, got {main_filter.agent_ids}"
    )

    assert comparison_filter.agent_versions == [11], (
        f"Fallback comparison should use agent_versions=[11], got {comparison_filter.agent_versions}"
    )
