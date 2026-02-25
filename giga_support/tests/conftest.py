"""Global pytest fixtures shared across Django app tests.

Provides lightweight factories for Team, AgentTemplate, Agent and
stubs any external dependencies needed for offline tests.
"""

import importlib
import sys
import types

import pytest


@pytest.fixture(autouse=True)
def stub_agents_mapping_client(monkeypatch):
    """Stub Agents ES mapping fetch to keep tests offline.

    Mirrors the per-app version under tests/agents but applies globally so
    any test that touches Agent/AgentTemplate creation doesn't attempt
    network calls.
    """
    try:
        mod = importlib.import_module("clients.agents_client")
        monkeypatch.setattr(mod, "fetch_mapping_sync", lambda mapping_type: {})
    except ModuleNotFoundError:
        # Provide a lightweight stand-in module if not present
        if "clients" not in sys.modules:
            pkg = types.ModuleType("clients")
            pkg.__path__ = []  # mark as package
            sys.modules["clients"] = pkg
        stub = types.ModuleType("clients.agents_client")
        stub.fetch_mapping_sync = lambda mapping_type: {}
        sys.modules["clients.agents_client"] = stub

    # Also patch any directly imported alias used inside agents.models
    try:
        agents_models = importlib.import_module("agents.models")
        if hasattr(agents_models, "fetch_mapping_sync"):
            monkeypatch.setattr(agents_models, "fetch_mapping_sync", lambda mapping_type: {})
    except Exception:
        pass


@pytest.fixture
def make_team():
    """Factory: create a Team in an org with a default workspace.

    Usage: team = make_team(org_id="org1", name="Ops")
    """
    from accounts.models import Team
    from workspace.models import Workspace

    def _make_team(org_id: str = "org1", name: str = "Team 1", **overrides):
        team = Team.objects.create(org_id=org_id, name=name, **overrides)
        # Create default workspace (required for test case operations)
        Workspace.objects.get_or_create(
            team=team,
            is_default=True,
            defaults={
                'org_id': org_id,
                'name': 'Production',
                'git_branch_name': 'main',
                'created_by_id': 'test',
            }
        )
        return team

    return _make_team


@pytest.fixture
def org_id():
    """Organization identifier used across tests."""
    return "org1"


@pytest.fixture
def team_id():
    """Team identifier used across tests."""
    return "team1"


@pytest.fixture
def user_id():
    """User identifier used across tests."""
    return "u1"


@pytest.fixture
def mutate_agent_for_parity():
    """Factory: mutate an Agent (and VoiceConfig) to non-defaults for parity checks.

    Ensures future field additions are detected by parity tests without manual edits.
    """
    from django.db import models
    from agents.models import Agent, VoiceConfig, ChatConfig
    import random

    def _choose_alt_choice(field, current):
        choices = [c[0] for c in (field.choices or [])]
        for val in choices:
            if val != current:
                return val
        return current

    def _mutate(agent: Agent, rng_seed: int = 1337):
        rng = random.Random(rng_seed)

        exclude_names = {
            "id",
            "version",
            "policies",
            "voice_config",
            "chat_settings",
            "created_at",
            "updated_at",
            "last_locked_by_id",
            "last_locked_by_name",
            "last_locked_date",
            "last_edited_by_id",
            "last_edited_by_name",
            "last_edited_date",
            "last_published_by_id",
            "last_published_by_name",
            "last_published_date",
        }

        for field in Agent._meta.fields:
            name = field.name
            if name in exclude_names:
                continue
            if isinstance(field, (models.OneToOneField,)):
                continue
            if isinstance(field, models.ForeignKey) and name != "agent_template":
                continue

            cur = getattr(agent, name)

            if isinstance(field, models.CharField):
                if field.choices:
                    setattr(agent, name, _choose_alt_choice(field, cur))
                else:
                    setattr(agent, name, f"{name}-val-{rng.randint(100,999)}")
            elif isinstance(field, models.TextField):
                setattr(agent, name, f"{name}-text-{rng.randint(100,999)}")
            elif isinstance(field, models.JSONField):
                setattr(agent, name, {"field": name, "rand": rng.randint(1, 10)})
            elif isinstance(field, models.IntegerField):
                setattr(agent, name, (cur or 0) + rng.randint(1, 5))
            elif isinstance(field, models.FloatField):
                setattr(agent, name, (cur or 0.0) + rng.random())
            elif isinstance(field, models.BooleanField):
                setattr(agent, name, not bool(cur))
            elif isinstance(field, models.DecimalField):
                continue
            elif isinstance(field, models.DateTimeField):
                continue

        if hasattr(agent, "commit_message"):
            agent.commit_message = "not-copied"

        agent.save()

        # Mutate VoiceConfig if present
        if getattr(agent, "voice_config", None):
            vc = agent.voice_config
            vc_exclude = {"id", "agent"}
            for f in VoiceConfig._meta.fields:
                fname = f.name
                if fname in vc_exclude:
                    continue
                cur = getattr(vc, fname)
                if isinstance(f, models.CharField):
                    if f.choices:
                        setattr(vc, fname, _choose_alt_choice(f, cur))
                    else:
                        setattr(vc, fname, f"{fname}-val-{rng.randint(100,999)}")
                elif isinstance(f, models.JSONField):
                    setattr(vc, fname, {"vc": fname, "rand": rng.randint(1, 10)})
                elif isinstance(f, models.IntegerField):
                    setattr(vc, fname, (cur or 0) + rng.randint(1, 5))
                elif isinstance(f, models.FloatField):
                    setattr(vc, fname, (cur or 0.0) + rng.random())
                elif isinstance(f, models.BooleanField):
                    setattr(vc, fname, not bool(cur))
            vc.save()

        # Mutate ChatConfig if present
        if getattr(agent, "chat_settings", None):
            cc = agent.chat_settings
            cc_exclude = {"id", "agent"}
            for f in ChatConfig._meta.fields:
                fname = f.name
                if fname in cc_exclude:
                    continue
                cur = getattr(cc, fname)
                if isinstance(f, models.BooleanField):
                    setattr(cc, fname, not bool(cur))
                elif isinstance(f, models.PositiveIntegerField):
                    setattr(cc, fname, (cur or 0) + rng.randint(1, 5))
            cc.save()

    return _mutate


@pytest.fixture
def assert_agent_parity():
    """Factory: assert Agent parity across scalar fields, VoiceConfig, ChatConfig, and key policy fields.

    Returns a function `(base, new, extra_exclude=set()) -> None` that raises
    on mismatches, listing differing fields.
    """
    from agents.models import Agent, VoiceConfig, ChatConfig

    DEFAULT_EXCLUDE = {
        "id",
        "version",
        "content_hash",  # Auto-computed hash field
        "published_at",  # Auto-set timestamp field
        "policies",
        "voice_config",
        "chat_settings",
        "created_at",
        "updated_at",
        "approval_requested_by_id",
        "approval_requested_by_name",
        "staged_changes",
        "last_locked_by_id",
        "last_locked_by_name",
        "last_locked_date",
        "last_edited_by_id",
        "last_edited_by_name",
        "last_edited_date",
        "last_published_by_id",
        "last_published_by_name",
        "last_published_date",
        "commit_message",
    }

    POLICY_FIELDS = [
        "has_policy_changes",
        "system_prompt_status",
        "scenarios",
        "supporting_docs",
        "rules",
        "brand",
        "overrides",
        "contradictions",
    ]

    def _assert(base: Agent, new: Agent, extra_exclude: set[str] | None = None):
        exclude = set(DEFAULT_EXCLUDE)
        if extra_exclude:
            exclude |= set(extra_exclude)

        mismatches = []
        for field in Agent._meta.fields:
            name = field.name
            if name in exclude:
                continue
            if getattr(base, name) != getattr(new, name):
                mismatches.append(name)

        # VoiceConfig
        vc_mismatches = []
        if getattr(base, "voice_config", None) and getattr(new, "voice_config", None):
            for f in VoiceConfig._meta.fields:
                fname = f.name
                if fname in {"id", "agent"}:
                    continue
                if getattr(base.voice_config, fname) != getattr(new.voice_config, fname):
                    vc_mismatches.append(fname)

        # ChatConfig
        cc_mismatches = []
        if getattr(base, "chat_settings", None) and getattr(new, "chat_settings", None):
            for f in ChatConfig._meta.fields:
                fname = f.name
                if fname in {"id", "agent"}:
                    continue
                if getattr(base.chat_settings, fname) != getattr(new.chat_settings, fname):
                    cc_mismatches.append(fname)

        # Policies (content parity, different PK is expected)
        pol_mismatches = [
            p for p in POLICY_FIELDS if getattr(base.policies, p) != getattr(new.policies, p)
        ]

        assert not mismatches, f"Agent field mismatches: {mismatches}"
        assert not vc_mismatches, f"VoiceConfig mismatches: {vc_mismatches}"
        assert not cc_mismatches, f"ChatConfig mismatches: {cc_mismatches}"
        assert new.policies_id != base.policies_id
        assert not pol_mismatches, f"Policy mismatches: {pol_mismatches}"

    return _assert


@pytest.fixture
def make_template():
    """Factory: create an AgentTemplate for a given org (optionally tied to a team).

    Usage: tpl = make_template(org_id="org1", name="T1", team=team)

    If no team is provided, one is auto-created for the org. This is required
    because TestCase (via TestCaseAssignment) requires a team.
    """
    from accounts.models import Team
    from agents.models import AgentTemplate
    from workspace.models import Workspace

    def _make_template(org_id: str = "org1", name: str = "T1", team=None, **overrides):
        # All AgentTemplates require a team (enforced by migration 0126).
        # Auto-create a default team for convenience in tests if none is provided.
        if team is None:
            team, created = Team.objects.get_or_create(
                org_id=org_id,
                is_default=True,
                defaults={"name": "Default Test Team"},
            )
            # Create default workspace if team was just created (required for test case operations)
            if created:
                Workspace.objects.get_or_create(
                    team=team,
                    is_default=True,
                    defaults={
                        'org_id': org_id,
                        'name': 'Production',
                    },
                )
        return AgentTemplate.objects.create(
            name=name,
            org_id=org_id,
            user_id="creator",
            team=team,
            **overrides,
        )

    return _make_template


@pytest.fixture
def make_agent():
    """Factory: create an Agent under a template.

    Usage: agent = make_agent(template=tpl, version=1)
    """
    from agents.models import Agent
    from workspace.models import Workspace

    def _make_agent(template, version: int | None = 1, **overrides):
        # If workspace not provided, get or create default workspace for the template's team
        if 'workspace' not in overrides:
            workspace, _ = Workspace.objects.get_or_create(
                team=template.team,
                is_default=True,
                defaults={
                    'org_id': template.org_id,
                    'name': 'Production',
                    'git_branch_name': 'main',
                    'created_by_id': 'test',
                }
            )
            overrides['workspace'] = workspace
        return Agent.objects.create(agent_template=template, version=version, **overrides)

    return _make_agent


@pytest.fixture
def make_action():
    """Factory: create an LLMActionVersion with the required template + workspace.

    Usage:
        action = make_action(team=team, name="get_user")          # draft
        action = make_action(team=team, name="get_user", publish=True)  # published version
    """
    from actions.models import LLMActionVersion, LLMActionTemplate
    from workspace.models import Workspace

    def _make_action(team, name: str = "test_action", org_id: str = "org1", publish=False, **overrides):
        description = overrides.pop('description', '')
        user_id = overrides.pop('user_id', 'test')
        template, _ = LLMActionTemplate.objects.get_or_create(
            name=name,
            team=team,
            defaults={
                'org_id': org_id,
                'description': description,
                'user_id': user_id,
            },
        )
        workspace, _ = Workspace.objects.get_or_create(
            team=team,
            is_default=True,
            defaults={
                'org_id': org_id,
                'name': 'Production',
                'git_branch_name': 'main',
                'created_by_id': 'test',
            },
        )

        # Always ensure a draft exists
        draft = LLMActionVersion.objects.get_draft(template, workspace)
        if not draft:
            draft = LLMActionVersion.objects.create_draft(
                template=template,
                workspace=workspace,
                name=name,
                org_id=org_id,
                team=team,
                description=description,
                user_id=user_id,
                **overrides,
            )
        else:
            # Update existing draft with overrides
            for k, v in overrides.items():
                setattr(draft, k, v)
            draft.save()

        if publish:
            return LLMActionVersion.objects.publish(template, workspace)
        return draft

    return _make_action


@pytest.fixture
def attach_actions(make_action):
    """Factory: attach LLM actions to an agent with is_available_to_llm flags."""
    from agents.models import AgentAction

    def _attach_actions(agent, items):
        """Attach actions to `agent`; returns created action ids in order.

        items format: list of (action_name, is_available_to_llm).
        """
        team = agent.agent_template.team
        created_ids = []
        for idx, (name, available) in enumerate(items, start=1):
            action = make_action(
                team=team,
                name=name,
                org_id="org1",
                description=f"action {idx}",
                user_id="u1",
                method="GET",
            )
            AgentAction.objects.create(
                agent=agent, action=action, is_available_to_llm=bool(available)
            )
            created_ids.append(action.id)
        return created_ids

    return _attach_actions


@pytest.fixture
def attach_reasoning():
    """Factory: set `agent.reasoning_actions` membership to `others`."""
    def _attach_reasoning(agent, others):
        agent.reasoning_actions.set(others)

    return _attach_reasoning


@pytest.fixture
def link_transfer():
    """Factory: create a transfer relationship from one agent to another."""
    from agents.models import AgentTransferableToRelationship

    def _link_transfer(from_agent, to_agent, instructions: str = "Transfer with context"):
        return AgentTransferableToRelationship.objects.create(
            from_agent=from_agent,
            to_agent=to_agent,
            transfer_instructions=instructions,
        )

    return _link_transfer


# ============================================================================
# Elasticsearch Test Fixtures
# ============================================================================

ELASTICSEARCH_TEST_HOST = "http://localhost:9200"

@pytest.fixture(scope="session")
def tickets_mappings():
    from clients.agents_client import fetch_mapping_sync
    
    return {
        "voice": fetch_mapping_sync("call"),
        "chat": fetch_mapping_sync("chat"),
        "email": fetch_mapping_sync("email")
    }


@pytest.fixture
def elasticsearch(tickets_mappings):
    """Provide a clean Elasticsearch instance for tests.
    
    Sets up test indices with production mappings, yields ES client, then tears down indices.
    """
    import os
    from elasticsearch import Elasticsearch
    from constants import ElasticIndexPrefix
    
    # Set env var so ElasticClient uses test instance
    os.environ["ELASTICSEARCH_TEST_HOST"] = ELASTICSEARCH_TEST_HOST
    
    es = Elasticsearch(ELASTICSEARCH_TEST_HOST)
    
    # Track indices created during test for cleanup
    created_indices = []
    
    def setup_index(org_id: str, prefix: ElasticIndexPrefix):
        """Create an index with production-like mappings."""
        from constants import READ_ALIAS_SUFFIX, WRITE_ALIAS_SUFFIX
        
        # Voice tickets use aliases (_read/_write), others use direct indices
        if prefix == ElasticIndexPrefix.VOICE_TICKETS:
            # Create concrete index with timestamp (simulating rollover pattern)
            concrete_index = f"{prefix}{org_id}-000001"
            read_alias = f"{prefix}{org_id}{READ_ALIAS_SUFFIX}"
            write_alias = f"{prefix}{org_id}{WRITE_ALIAS_SUFFIX}"
            
            # Add aliases to the mapping
            mappings = {**tickets_mappings["voice"], "aliases": {read_alias: {}, write_alias: {}}}
            
            if not es.indices.exists(index=concrete_index):
                es.indices.create(index=concrete_index, body=mappings)
                created_indices.append(concrete_index)
        elif prefix == ElasticIndexPrefix.CHAT_TICKETS:
            # Chat uses direct index (no aliases yet)
            index_name = f"{prefix}{org_id}"
            
            if not es.indices.exists(index=index_name):
                es.indices.create(index=index_name, body=tickets_mappings["chat"])
                created_indices.append(index_name)
        elif prefix == ElasticIndexPrefix.EMAIL_TICKETS:
            # Email uses direct index (no aliases yet)
            index_name = f"{prefix}{org_id}"
            
            if not es.indices.exists(index=index_name):
                es.indices.create(index=index_name, body=tickets_mappings["email"])
                created_indices.append(index_name)
        else:
            raise ValueError(f"Unsupported index prefix: {prefix}")
    
    # Provide setup function and ES client to test
    es.setup_index = setup_index
    
    yield es
    
    # Cleanup: delete all indices created during test
    # Only delete concrete indices; aliases are automatically removed when index is deleted
    for index_name in created_indices:
        try:
            if es.indices.exists(index=index_name):
                es.indices.delete(index=index_name)
        except Exception as e:
            print(f"Warning: Failed to delete test index {index_name}: {e}")


@pytest.fixture
def es_ticket_factory(elasticsearch):
    """Generic factory to insert any ticket type into Elasticsearch.
    
    Supports VOICE, CHAT, and EMAIL tickets based on TicketMedium.
    
    Usage:
        from services.types import TicketMedium
        
        # Voice ticket
        es_ticket_factory(
            ticket_id="call-123",
            org_id="org1",
            ticket_medium=TicketMedium.VOICE,
            messages=[{"role": "user", "content": "Hello"}]
        )
        
        # Chat ticket
        es_ticket_factory(
            ticket_id="conv-456",
            org_id="org1",
            ticket_medium=TicketMedium.CHAT,
            messages=[{"role": "user", "content": "Help me"}]
        )
        
        # Email ticket
        es_ticket_factory(
            ticket_id="email-789",
            org_id="org1",
            ticket_medium=TicketMedium.EMAIL,
            emails=[{"from": "user@example.com", "to": "support@example.com"}]
        )
    """
    from constants import ElasticIndexPrefix
    from services.types import TicketMedium
    
    def _create_ticket(
        ticket_id: str,
        org_id: str,
        ticket_medium: TicketMedium,
        messages: list = None,
        emails: list = None,
        **extra_fields
    ):
        """Insert a ticket document into ES based on ticket medium."""
        from constants import WRITE_ALIAS_SUFFIX
        
        import time
        # Use epoch timestamp for created_at (model expects int, not string)
        default_created_at = int(time.time() * 1000)  # milliseconds
        
        # Determine index prefix and ID field based on ticket medium
        if ticket_medium == TicketMedium.VOICE:
            prefix = ElasticIndexPrefix.VOICE_TICKETS
            id_field = "call_id"
            doc = {
                id_field: ticket_id,
                "org_id": org_id,
                "messages": messages or [],
                "created_at": default_created_at,
                "finished_at": default_created_at,
                "call_medium": "inbound",
                "sentiment_score": 0.5,
                "status": "completed",
                "agent_config": {"name": "Test Agent"},
                # Required for HallucinationResponse model validation (result is required)
                "hallucination_beta": {"severity": "None", "result": False},
                **extra_fields
            }
            # Voice uses write alias for indexing
            index_name = f"{prefix}{org_id}{WRITE_ALIAS_SUFFIX}"
        elif ticket_medium == TicketMedium.CHAT:
            prefix = ElasticIndexPrefix.CHAT_TICKETS
            id_field = "conversation_id"
            doc = {
                id_field: ticket_id,
                "org_id": org_id,
                "messages": messages or [],
                "created_at": default_created_at,
                "finished_at": default_created_at,
                "status": "completed",
                "agent_config": {"name": "Test Agent"},
                # Required for HallucinationResponse model validation (result is required)
                "hallucination_beta": {"severity": "None", "result": False},
                **extra_fields
            }
            # Chat uses direct index
            index_name = f"{prefix}{org_id}"
        elif ticket_medium == TicketMedium.EMAIL:
            prefix = ElasticIndexPrefix.EMAIL_TICKETS
            id_field = "conversation_id"
            doc = {
                id_field: ticket_id,
                "org_id": org_id,
                "messages": emails or [],  # ES schema uses 'messages'
                "created_at": default_created_at,
                "finished_at": default_created_at,
                "status": "completed",
                "agent_config": {"name": "Test Agent"},
                **extra_fields
            }
            # Email uses direct index
            index_name = f"{prefix}{org_id}"
        
        # Ensure index/aliases exist
        elasticsearch.setup_index(org_id, prefix)
        
        # Index document
        response = elasticsearch.index(index=index_name, body=doc)
        
        # Refresh to make document immediately searchable
        if ticket_medium == TicketMedium.VOICE:
            concrete_index = f"{prefix}{org_id}-000001"
            elasticsearch.indices.refresh(index=concrete_index)
        else:
            elasticsearch.indices.refresh(index=index_name)
        
        return response
    
    return _create_ticket
