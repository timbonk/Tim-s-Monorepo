"""
Tests for the entity comparator module.

Tests change detection between git-serialized entities and database state.
"""


from git_sync.comparator import (
    ChangeDetector,
    ChangeStatus,
    entities_equal,
    normalize_for_comparison,
    strip_volatile_ids,
)


class TestStripVolatileIds:
    """Tests for strip_volatile_ids function."""

    def test_removes_id_from_dict(self):
        """Should remove 'id' key from a dict."""
        data = {"id": "abc123", "name": "Test", "value": 42}
        result = strip_volatile_ids(data)

        assert "id" not in result
        assert result["name"] == "Test"
        assert result["value"] == 42

    def test_removes_nested_ids(self):
        """Should remove 'id' keys from nested dicts."""
        data = {
            "id": "root",
            "child": {
                "id": "child-id",
                "name": "Child",
            },
        }
        result = strip_volatile_ids(data)

        assert "id" not in result
        assert "id" not in result["child"]
        assert result["child"]["name"] == "Child"

    def test_handles_list_of_dicts(self):
        """Should remove 'id' from dicts inside lists."""
        data = {
            "blocks": [
                {"id": "block1", "type": "paragraph", "content": "Hello"},
                {"id": "block2", "type": "heading", "content": "Title"},
            ],
        }
        result = strip_volatile_ids(data)

        assert len(result["blocks"]) == 2
        for block in result["blocks"]:
            assert "id" not in block
        assert result["blocks"][0]["type"] == "paragraph"
        assert result["blocks"][1]["content"] == "Title"

    def test_handles_deeply_nested_structure(self):
        """Should handle deeply nested dicts and lists."""
        data = {
            "id": "root",
            "level1": {
                "id": "l1",
                "level2": [
                    {
                        "id": "l2a",
                        "level3": {
                            "id": "l3",
                            "value": "deep",
                        },
                    },
                ],
            },
        }
        result = strip_volatile_ids(data)

        assert "id" not in result
        assert "id" not in result["level1"]
        assert "id" not in result["level1"]["level2"][0]
        assert "id" not in result["level1"]["level2"][0]["level3"]
        assert result["level1"]["level2"][0]["level3"]["value"] == "deep"

    def test_preserves_non_id_keys(self):
        """Should preserve all other keys."""
        data = {
            "id": "remove-me",
            "user_id": "keep-me",
            "agent_id": "keep-me-too",
            "identifier": "also-keep",
        }
        result = strip_volatile_ids(data)

        assert "id" not in result
        assert result["user_id"] == "keep-me"
        assert result["agent_id"] == "keep-me-too"
        assert result["identifier"] == "also-keep"

    def test_handles_primitives(self):
        """Should return primitives unchanged."""
        assert strip_volatile_ids("string") == "string"
        assert strip_volatile_ids(42) == 42
        assert strip_volatile_ids(None) is None
        assert strip_volatile_ids(True) is True

    def test_handles_empty_structures(self):
        """Should handle empty dicts and lists."""
        assert strip_volatile_ids({}) == {}
        assert strip_volatile_ids([]) == []


class TestNormalizeForComparison:
    """Tests for normalize_for_comparison function."""

    def test_excludes_internal_fields(self):
        """Should exclude all INTERNAL_FIELDS."""
        data = {
            "git_name": "my-agent",
            "name": "My Agent",
            "agent_id": "agent_123",
            "version_id": "v_456",
            "created_at": "2024-01-01",
            "org_id": "org_789",
            "team_id": "team_abc",
        }
        result = normalize_for_comparison(data)

        # Internal fields should be excluded
        for field in ["agent_id", "version_id", "created_at", "org_id", "team_id"]:
            assert field not in result

        # Non-internal fields should be preserved
        assert result["git_name"] == "my-agent"
        assert result["name"] == "My Agent"

    def test_preserves_empty_fields_in_preserve_list(self):
        """Should preserve empty lists/dicts for PRESERVE_EMPTY_FIELDS."""
        data = {
            "git_name": "my-agent",
            "code_blocks": [],
            "scenarios": [],
            "tags": [],
        }
        result = normalize_for_comparison(data)

        # Empty lists should be preserved for these fields
        assert result["code_blocks"] == []
        assert result["scenarios"] == []
        assert result["tags"] == []

    def test_removes_empty_non_preserved_fields(self):
        """Should remove empty dicts/lists for non-preserved fields."""
        data = {
            "git_name": "my-agent",
            "name": "My Agent",
            "random_list": [],
            "random_dict": {},
        }
        result = normalize_for_comparison(data)

        assert "random_list" not in result
        assert "random_dict" not in result
        assert result["git_name"] == "my-agent"

    def test_removes_none_values(self):
        """Should remove None values."""
        data = {
            "git_name": "my-agent",
            "name": "My Agent",
            "description": None,
            "rules": None,
        }
        result = normalize_for_comparison(data)

        assert "description" not in result
        assert "rules" not in result
        assert result["git_name"] == "my-agent"
        assert result["name"] == "My Agent"

    def test_uses_comparison_fields_filter(self):
        """Should only include specified comparison_fields."""
        data = {
            "git_name": "my-agent",
            "name": "My Agent",
            "llm_model": {"model": "gpt-4"},
            "extra_field": "ignore-me",
        }
        comparison_fields = {"git_name", "llm_model"}
        result = normalize_for_comparison(data, comparison_fields=comparison_fields)

        assert "git_name" in result
        assert "llm_model" in result
        assert "name" not in result
        assert "extra_field" not in result

    def test_respects_exclude_fields(self):
        """Should exclude additional fields via exclude_fields."""
        data = {
            "git_name": "my-agent",
            "name": "My Agent",
            "custom_metadata": "exclude-me",
        }
        result = normalize_for_comparison(data, exclude_fields={"custom_metadata"})

        assert "custom_metadata" not in result
        assert result["git_name"] == "my-agent"

    def test_strips_volatile_ids_from_nested(self):
        """Should strip volatile IDs from nested structures."""
        data = {
            "git_name": "my-agent",
            "rules": {
                "id": "block-123",
                "content": "Be helpful",
            },
        }
        result = normalize_for_comparison(data)

        assert "id" not in result["rules"]
        assert result["rules"]["content"] == "Be helpful"


class TestEntitiesEqual:
    """Tests for entities_equal function."""

    def test_identical_entities_are_equal(self):
        """Should return True for identical entities."""
        entity1 = {
            "git_name": "my-agent",
            "name": "My Agent",
            "llm_model": {"model": "gpt-4"},
        }
        entity2 = {
            "git_name": "my-agent",
            "name": "My Agent",
            "llm_model": {"model": "gpt-4"},
        }
        assert entities_equal(entity1, entity2) is True

    def test_equal_when_only_internal_fields_differ(self):
        """Should return True when only internal fields differ."""
        entity1 = {
            "git_name": "my-agent",
            "name": "My Agent",
            "agent_id": "agent_111",
            "created_at": "2024-01-01",
        }
        entity2 = {
            "git_name": "my-agent",
            "name": "My Agent",
            "agent_id": "agent_222",
            "created_at": "2024-06-15",
        }
        assert entities_equal(entity1, entity2) is True

    def test_not_equal_when_comparison_fields_differ(self):
        """Should return False when comparison fields differ."""
        entity1 = {
            "git_name": "my-agent",
            "name": "My Agent",
            "llm_model": {"model": "gpt-4"},
        }
        entity2 = {
            "git_name": "my-agent",
            "name": "My Agent",
            "llm_model": "gpt-4o",
        }
        assert entities_equal(entity1, entity2) is False

    def test_uses_comparison_fields_parameter(self):
        """Should only compare specified fields."""
        entity1 = {
            "git_name": "my-agent",
            "name": "Name 1",
            "llm_model": {"model": "gpt-4"},
        }
        entity2 = {
            "git_name": "my-agent",
            "name": "Name 2",  # Different but not in comparison_fields
            "llm_model": {"model": "gpt-4"},
        }
        comparison_fields = {"git_name", "llm_model"}
        assert entities_equal(entity1, entity2, comparison_fields) is True

    def test_handles_nested_content(self):
        """Should correctly compare nested content."""
        entity1 = {
            "git_name": "my-agent",
            "rules": {"content": "Be helpful", "type": "text"},
        }
        entity2 = {
            "git_name": "my-agent",
            "rules": {"content": "Be helpful", "type": "text"},
        }
        assert entities_equal(entity1, entity2) is True

    def test_detects_nested_changes(self):
        """Should detect changes in nested content."""
        entity1 = {
            "git_name": "my-agent",
            "rules": {"content": "Be helpful"},
        }
        entity2 = {
            "git_name": "my-agent",
            "rules": {"content": "Be very helpful"},
        }
        assert entities_equal(entity1, entity2) is False


class TestChangeDetectorCompare:
    """Tests for ChangeDetector.compare method."""

    def test_compare_returns_new_when_current_is_none(self):
        """Should return NEW when current_data is None."""
        detector = ChangeDetector()
        git_data = {"git_name": "my-agent", "name": "My Agent"}

        result = detector.compare("agents", git_data, None)

        assert result == ChangeStatus.NEW

    def test_compare_returns_unchanged_when_equal(self):
        """Should return UNCHANGED when entities are equal."""
        detector = ChangeDetector()
        git_data = {
            "git_name": "my-agent",
            "llm_model": {"model": "gpt-4"},
            "preprocessing_code": "x = 1",
        }
        current_data = {
            "git_name": "my-agent",
            "llm_model": {"model": "gpt-4"},
            "preprocessing_code": "x = 1",
            "agent_id": "agent_123",  # Internal field, should be ignored
        }

        result = detector.compare("agents", git_data, current_data)

        assert result == ChangeStatus.UNCHANGED

    def test_compare_returns_changed_when_different(self):
        """Should return CHANGED when entities differ."""
        detector = ChangeDetector()
        git_data = {
            "git_name": "my-agent",
            "llm_model": "gpt-4o",  # Changed
        }
        current_data = {
            "git_name": "my-agent",
            "llm_model": {"model": "gpt-4"},
        }

        result = detector.compare("agents", git_data, current_data)

        assert result == ChangeStatus.CHANGED

    def test_compare_shared_policy(self):
        """Should compare shared policy entities."""
        detector = ChangeDetector()

        git_data = {
            "git_name": "my-policy",
            "policy_type": "rules",
            "blocks_snapshot": [{"content": "Rule 1"}],
        }

        # New policy
        assert detector.compare("shared_policies", git_data, None) == ChangeStatus.NEW

        # Unchanged
        current_data = {
            "git_name": "my-policy",
            "policy_type": "rules",
            "blocks_snapshot": [{"content": "Rule 1"}],
        }
        assert detector.compare("shared_policies", git_data, current_data) == ChangeStatus.UNCHANGED

        # Changed
        current_data["blocks_snapshot"] = [{"content": "Rule 1 updated"}]
        assert detector.compare("shared_policies", git_data, current_data) == ChangeStatus.CHANGED

    def test_compare_shared_policy_runtime_condition_expr(self):
        """Should detect changes to runtime_condition_expr."""
        detector = ChangeDetector()

        git_data = {
            "git_name": "my-policy",
            "policy_type": "scenario",
            "blocks_snapshot": [{"content": "Rule 1"}],
            "runtime_condition_expr": "account_type == 'premium'",
        }

        current_data = {
            "git_name": "my-policy",
            "policy_type": "scenario",
            "blocks_snapshot": [{"content": "Rule 1"}],
            "runtime_condition_expr": "",
        }

        assert detector.compare("shared_policies", git_data, current_data) == ChangeStatus.CHANGED

        # Unchanged when expressions match
        current_data["runtime_condition_expr"] = "account_type == 'premium'"
        assert detector.compare("shared_policies", git_data, current_data) == ChangeStatus.UNCHANGED

    def test_compare_shared_code(self):
        """Should compare shared code entities."""
        detector = ChangeDetector()

        git_data = {
            "name": "helper_func",
            "git_name": "helper-func",
            "description": "A helper function",
            "kind": "executable_block",
            "code": "return {'result': True}",
            "input_schema": {},
        }

        assert detector.compare("shared_code", git_data, None) == ChangeStatus.NEW

        current_data = {
            "name": "helper_func",
            "git_name": "helper-func",
            "description": "A helper function",
            "kind": "executable_block",
            "code": "return {'result': True}",
            "input_schema": {},
            "version": 1.0,  # DB-only field, should be ignored
        }
        assert detector.compare("shared_code", git_data, current_data) == ChangeStatus.UNCHANGED

        # Code content change should be detected (not version)
        current_data["code"] = "return {'result': False}"
        assert detector.compare("shared_code", git_data, current_data) == ChangeStatus.CHANGED

    def test_compare_action(self):
        """Should compare action entities."""
        detector = ChangeDetector()

        git_data = {
            "git_name": "get-user",
            "name": "get_user",
            "method": "GET",
            "url": "https://api.example.com/user",
        }

        assert detector.compare("actions", git_data, None) == ChangeStatus.NEW

        current_data = {
            "git_name": "get-user",
            "name": "get_user",
            "method": "GET",
            "url": "https://api.example.com/user",
        }
        assert detector.compare("actions", git_data, current_data) == ChangeStatus.UNCHANGED

        current_data["url"] = "https://api.example.com/v2/user"
        assert detector.compare("actions", git_data, current_data) == ChangeStatus.CHANGED

    def test_compare_test_case(self):
        """Should compare test case entities."""
        detector = ChangeDetector()

        git_data = {
            "git_name": "happy-path",
            "name": "Happy Path Test",
            "sample_conversation": [{"role": "user", "content": "Hello"}],
            "tags": ["smoke"],
        }

        assert detector.compare("test_cases", git_data, None) == ChangeStatus.NEW

        current_data = {
            "git_name": "happy-path",
            "name": "Happy Path Test",
            "sample_conversation": [{"role": "user", "content": "Hello"}],
            "tags": ["smoke"],
        }
        assert detector.compare("test_cases", git_data, current_data) == ChangeStatus.UNCHANGED


class TestChangeDetectorDetectAllChanges:
    """Tests for ChangeDetector.detect_all_changes method."""

    def test_categorizes_multiple_entities(self):
        """Should correctly categorize NEW, CHANGED, UNCHANGED entities."""
        detector = ChangeDetector()

        git_entities = {
            "agents": [
                {"git_name": "new-agent", "llm_model": {"model": "gpt-4"}},
                {"git_name": "changed-agent", "llm_model": "gpt-4o"},
                {"git_name": "unchanged-agent", "llm_model": {"model": "gpt-4"}},
            ],
        }

        current_state = {
            "agents": {
                "changed-agent": {"git_name": "changed-agent", "llm_model": {"model": "gpt-4"}},
                "unchanged-agent": {"git_name": "unchanged-agent", "llm_model": {"model": "gpt-4"}},
            },
        }

        results = detector.detect_all_changes(git_entities, current_state)

        # Verify categorization
        agent_results = results["agents"]
        assert len(agent_results) == 3

        statuses = {item[0]["git_name"]: item[1] for item in agent_results}
        assert statuses["new-agent"] == ChangeStatus.NEW
        assert statuses["changed-agent"] == ChangeStatus.CHANGED
        assert statuses["unchanged-agent"] == ChangeStatus.UNCHANGED

    def test_handles_missing_entities_in_current_state(self):
        """Should treat missing entities as NEW."""
        detector = ChangeDetector()

        git_entities = {
            "agents": [
                {"git_name": "agent-1", "llm_model": {"model": "gpt-4"}},
                {"git_name": "agent-2", "llm_model": {"model": "gpt-4"}},
            ],
        }

        current_state = {
            "agents": {},  # No existing agents
        }

        results = detector.detect_all_changes(git_entities, current_state)

        # All should be NEW
        for _, status in results["agents"]:
            assert status == ChangeStatus.NEW

    def test_handles_multiple_entity_types(self):
        """Should handle multiple entity types in one call."""
        detector = ChangeDetector()

        git_entities = {
            "agents": [{"git_name": "my-agent", "llm_model": {"model": "gpt-4"}}],
            "shared_policies": [{"git_name": "my-policy", "policy_type": "rules"}],
            "actions": [{"git_name": "my-action", "name": "get_user"}],
        }

        current_state = {
            "agents": {},
            "shared_policies": {"my-policy": {"git_name": "my-policy", "policy_type": "rules"}},
            "actions": {},
        }

        results = detector.detect_all_changes(git_entities, current_state)

        assert results["agents"][0][1] == ChangeStatus.NEW
        assert results["shared_policies"][0][1] == ChangeStatus.UNCHANGED
        assert results["actions"][0][1] == ChangeStatus.NEW

    def test_handles_empty_git_entities(self):
        """Should handle empty git entities gracefully."""
        detector = ChangeDetector()

        git_entities = {}
        current_state = {"agents": {"my-agent": {}}}

        results = detector.detect_all_changes(git_entities, current_state)

        # Should have empty lists for all entity types
        assert results["agents"] == []
        assert results["shared_policies"] == []


class TestChangeDetectorFilterChangedEntities:
    """Tests for ChangeDetector.filter_changed_entities method."""

    def test_returns_new_and_changed_by_default(self):
        """Should return NEW and CHANGED entities by default."""
        detector = ChangeDetector()

        change_results = {
            "agents": [
                ({"git_name": "new-agent"}, ChangeStatus.NEW),
                ({"git_name": "changed-agent"}, ChangeStatus.CHANGED),
                ({"git_name": "unchanged-agent"}, ChangeStatus.UNCHANGED),
            ],
        }

        filtered = detector.filter_changed_entities(change_results)

        assert len(filtered["agents"]) == 2
        git_names = [e["git_name"] for e in filtered["agents"]]
        assert "new-agent" in git_names
        assert "changed-agent" in git_names
        assert "unchanged-agent" not in git_names

    def test_respects_include_new_flag(self):
        """Should exclude NEW when include_new=False."""
        detector = ChangeDetector()

        change_results = {
            "agents": [
                ({"git_name": "new-agent"}, ChangeStatus.NEW),
                ({"git_name": "changed-agent"}, ChangeStatus.CHANGED),
            ],
        }

        filtered = detector.filter_changed_entities(change_results, include_new=False)

        assert len(filtered["agents"]) == 1
        assert filtered["agents"][0]["git_name"] == "changed-agent"

    def test_respects_include_changed_flag(self):
        """Should exclude CHANGED when include_changed=False."""
        detector = ChangeDetector()

        change_results = {
            "agents": [
                ({"git_name": "new-agent"}, ChangeStatus.NEW),
                ({"git_name": "changed-agent"}, ChangeStatus.CHANGED),
            ],
        }

        filtered = detector.filter_changed_entities(change_results, include_changed=False)

        assert len(filtered["agents"]) == 1
        assert filtered["agents"][0]["git_name"] == "new-agent"

    def test_returns_empty_when_both_flags_false(self):
        """Should return empty lists when both flags are False."""
        detector = ChangeDetector()

        change_results = {
            "agents": [
                ({"git_name": "new-agent"}, ChangeStatus.NEW),
                ({"git_name": "changed-agent"}, ChangeStatus.CHANGED),
            ],
        }

        filtered = detector.filter_changed_entities(
            change_results, include_new=False, include_changed=False
        )

        assert filtered["agents"] == []

    def test_handles_multiple_entity_types(self):
        """Should filter multiple entity types correctly."""
        detector = ChangeDetector()

        change_results = {
            "agents": [
                ({"git_name": "new-agent"}, ChangeStatus.NEW),
                ({"git_name": "unchanged-agent"}, ChangeStatus.UNCHANGED),
            ],
            "actions": [
                ({"git_name": "changed-action"}, ChangeStatus.CHANGED),
                ({"git_name": "unchanged-action"}, ChangeStatus.UNCHANGED),
            ],
        }

        filtered = detector.filter_changed_entities(change_results)

        assert len(filtered["agents"]) == 1
        assert filtered["agents"][0]["git_name"] == "new-agent"
        assert len(filtered["actions"]) == 1
        assert filtered["actions"][0]["git_name"] == "changed-action"


class TestGetChangeSummary:
    """Tests for ChangeDetector.get_change_summary method."""

    def test_summarizes_changes(self):
        """Should return counts for each change status."""
        detector = ChangeDetector()

        change_results = {
            "agents": [
                ({"git_name": "a1"}, ChangeStatus.NEW),
                ({"git_name": "a2"}, ChangeStatus.NEW),
                ({"git_name": "a3"}, ChangeStatus.CHANGED),
                ({"git_name": "a4"}, ChangeStatus.UNCHANGED),
                ({"git_name": "a5"}, ChangeStatus.UNCHANGED),
                ({"git_name": "a6"}, ChangeStatus.UNCHANGED),
            ],
        }

        summary = detector.get_change_summary(change_results)

        assert summary["agents"]["new"] == 2
        assert summary["agents"]["changed"] == 1
        assert summary["agents"]["unchanged"] == 3

    def test_handles_empty_results(self):
        """Should return zero counts for empty results."""
        detector = ChangeDetector()

        change_results = {"agents": []}

        summary = detector.get_change_summary(change_results)

        assert summary["agents"]["new"] == 0
        assert summary["agents"]["changed"] == 0
        assert summary["agents"]["unchanged"] == 0
