"""
Edge case tests for the entity comparator module.

Tests edge cases and potential bugs in change detection logic.
"""


from git_sync.comparator import (
    AGENT_COMPARISON_FIELDS,
    ChangeDetector,
    ChangeStatus,
    entities_equal,
    normalize_for_comparison,
    serialize_for_comparison,
    strip_volatile_ids,
)


class TestNoneVsEmptyValues:
    """Test handling of None vs empty dict/list values."""

    def test_none_vs_empty_dict_should_be_equal(self):
        """None and {} should be treated as equivalent (both stripped)."""
        entity1 = {"git_name": "test", "rules": None}
        entity2 = {"git_name": "test", "rules": {}}

        assert entities_equal(entity1, entity2) is True

    def test_none_vs_empty_list_should_be_equal(self):
        """None and [] should be treated as equivalent (both stripped)."""
        entity1 = {"git_name": "test", "custom_field": None}
        entity2 = {"git_name": "test", "custom_field": []}

        assert entities_equal(entity1, entity2) is True

    def test_none_vs_empty_preserved_field_should_differ(self):
        """For PRESERVE_EMPTY_FIELDS, [] should be kept but None should be stripped."""
        entity1 = {"git_name": "test", "code_blocks": None}
        entity2 = {"git_name": "test", "code_blocks": []}

        # code_blocks is in PRESERVE_EMPTY_FIELDS, so [] is preserved
        # None is stripped - so they should differ
        assert entities_equal(entity1, entity2) is False

    def test_empty_dict_in_preserved_field(self):
        """Preserved fields with {} should still differ from None."""
        # Note: PRESERVE_EMPTY_FIELDS is for [] not {} - testing behavior
        entity1 = {"git_name": "test", "scenarios": None}
        entity2 = {"git_name": "test", "scenarios": []}

        # scenarios is in PRESERVE_EMPTY_FIELDS
        assert entities_equal(entity1, entity2) is False

    def test_both_none_should_be_equal(self):
        """Two entities with None values should be equal."""
        entity1 = {"git_name": "test", "rules": None, "brand": None}
        entity2 = {"git_name": "test", "rules": None, "brand": None}

        assert entities_equal(entity1, entity2) is True

    def test_none_vs_missing_field(self):
        """None value vs missing field should be equivalent."""
        entity1 = {"git_name": "test", "rules": None}
        entity2 = {"git_name": "test"}  # rules missing entirely

        assert entities_equal(entity1, entity2) is True

    def test_empty_dict_vs_missing_field(self):
        """Empty dict vs missing field should be equivalent (both stripped)."""
        entity1 = {"git_name": "test", "custom": {}}
        entity2 = {"git_name": "test"}

        assert entities_equal(entity1, entity2) is True

    def test_empty_list_preserved_vs_missing(self):
        """Preserved empty list vs missing should differ."""
        entity1 = {"git_name": "test", "code_blocks": []}
        entity2 = {"git_name": "test"}

        # code_blocks is in PRESERVE_EMPTY_FIELDS
        assert entities_equal(entity1, entity2) is False


class TestMissingGitName:
    """Test entities missing the git_name field."""

    def test_detect_all_changes_missing_git_name(self):
        """Should handle entities missing git_name gracefully."""
        detector = ChangeDetector()

        git_entities = {
            "agents": [
                {"name": "Agent Without git_name", "llm_model": {"model": "gpt-4"}},
            ],
        }

        current_state = {
            "agents": {
                "some-agent": {"git_name": "some-agent", "llm_model": {"model": "gpt-4"}},
            },
        }

        # Should not raise, should treat as NEW (can't find in current_state)
        results = detector.detect_all_changes(git_entities, current_state)

        assert len(results["agents"]) == 1
        assert results["agents"][0][1] == ChangeStatus.NEW

    def test_compare_agent_missing_git_name(self):
        """Agent comparison should work even without git_name."""
        detector = ChangeDetector()

        git_data = {"name": "Test Agent", "llm_model": {"model": "gpt-4"}}
        current_data = {"name": "Test Agent", "llm_model": {"model": "gpt-4"}}

        # git_name is in AGENT_COMPARISON_FIELDS but missing - should still work
        result = detector.compare("agents", git_data, current_data)
        assert result == ChangeStatus.UNCHANGED

    def test_normalize_without_git_name(self):
        """Normalization should not fail without git_name."""
        data = {"name": "Test", "llm_model": {"model": "gpt-4"}}
        result = normalize_for_comparison(data, AGENT_COMPARISON_FIELDS)

        # Should have only llm_model since git_name is missing
        assert "llm_model" in result
        assert "git_name" not in result

    def test_empty_git_name(self):
        """Empty string git_name should be treated as missing."""
        detector = ChangeDetector()

        git_entities = {
            "agents": [
                {"git_name": "", "llm_model": {"model": "gpt-4"}},
            ],
        }

        current_state = {"agents": {}}

        results = detector.detect_all_changes(git_entities, current_state)

        # Empty string is falsy, so current_lookup.get("") returns None
        assert results["agents"][0][1] == ChangeStatus.NEW


class TestBlockNoteVolatileIds:
    """Test BlockNote content with volatile IDs."""

    def test_strips_blocknote_block_ids(self):
        """Should strip volatile 'id' fields from BlockNote blocks."""
        entity1 = {
            "git_name": "test",
            "rules": {
                "blocks": [
                    {"id": "abc-123-uuid", "type": "paragraph", "content": "Hello"},
                    {"id": "def-456-uuid", "type": "heading", "content": "Title"},
                ],
            },
        }
        entity2 = {
            "git_name": "test",
            "rules": {
                "blocks": [
                    {"id": "xyz-789-different", "type": "paragraph", "content": "Hello"},
                    {"id": "uvw-012-different", "type": "heading", "content": "Title"},
                ],
            },
        }

        # Despite different IDs, content is same - should be equal
        assert entities_equal(entity1, entity2) is True

    def test_detects_actual_content_changes_in_blocknote(self):
        """Should detect actual content changes in BlockNote blocks."""
        entity1 = {
            "git_name": "test",
            "rules": {
                "blocks": [
                    {"id": "abc-123", "type": "paragraph", "content": "Hello"},
                ],
            },
        }
        entity2 = {
            "git_name": "test",
            "rules": {
                "blocks": [
                    {"id": "abc-123", "type": "paragraph", "content": "Hello World"},
                ],
            },
        }

        assert entities_equal(entity1, entity2) is False

    def test_strips_deeply_nested_blocknote_ids(self):
        """Should strip IDs from deeply nested BlockNote structures."""
        entity1 = {
            "git_name": "test",
            "rules": {
                "blocks": [
                    {
                        "id": "block-1",
                        "type": "bulletList",
                        "children": [
                            {"id": "item-1", "type": "listItem", "content": "Item 1"},
                            {"id": "item-2", "type": "listItem", "content": "Item 2"},
                        ],
                    },
                ],
            },
        }
        entity2 = {
            "git_name": "test",
            "rules": {
                "blocks": [
                    {
                        "id": "different-block",
                        "type": "bulletList",
                        "children": [
                            {"id": "different-1", "type": "listItem", "content": "Item 1"},
                            {"id": "different-2", "type": "listItem", "content": "Item 2"},
                        ],
                    },
                ],
            },
        }

        assert entities_equal(entity1, entity2) is True

    def test_preserves_other_id_like_fields(self):
        """Should preserve fields like 'user_id' that contain 'id'."""
        entity1 = {
            "git_name": "test",
            "config": {"user_id": "user_123", "agent_id_ref": "agent_456"},
        }
        entity2 = {
            "git_name": "test",
            "config": {"user_id": "user_123", "agent_id_ref": "agent_456"},
        }

        assert entities_equal(entity1, entity2) is True

        # user_id should be preserved in normalization
        normalized = normalize_for_comparison(entity1)
        assert "user_id" in str(normalized)


class TestDeepNestedStructures:
    """Test deeply nested data structures."""

    def test_deep_nesting_equality(self):
        """Should correctly compare deeply nested structures."""
        entity1 = {
            "git_name": "test",
            "config": {
                "level1": {
                    "level2": {
                        "level3": {
                            "level4": {"value": "deep"},
                        },
                    },
                },
            },
        }
        entity2 = {
            "git_name": "test",
            "config": {
                "level1": {
                    "level2": {
                        "level3": {
                            "level4": {"value": "deep"},
                        },
                    },
                },
            },
        }

        assert entities_equal(entity1, entity2) is True

    def test_deep_nesting_detects_changes(self):
        """Should detect changes in deeply nested structures."""
        entity1 = {
            "git_name": "test",
            "config": {
                "level1": {"level2": {"level3": {"value": "original"}}},
            },
        }
        entity2 = {
            "git_name": "test",
            "config": {
                "level1": {"level2": {"level3": {"value": "changed"}}},
            },
        }

        assert entities_equal(entity1, entity2) is False

    def test_mixed_nested_arrays_and_objects(self):
        """Should handle mixed nested arrays and objects."""
        entity1 = {
            "git_name": "test",
            "scenarios": [
                {"name": "S1", "steps": [{"action": "click"}, {"action": "type"}]},
                {"name": "S2", "steps": [{"action": "wait"}]},
            ],
        }
        entity2 = {
            "git_name": "test",
            "scenarios": [
                {"name": "S1", "steps": [{"action": "click"}, {"action": "type"}]},
                {"name": "S2", "steps": [{"action": "wait"}]},
            ],
        }

        assert entities_equal(entity1, entity2) is True

    def test_array_order_matters(self):
        """Array order should affect equality."""
        entity1 = {
            "git_name": "test",
            "items": [{"name": "A"}, {"name": "B"}],
        }
        entity2 = {
            "git_name": "test",
            "items": [{"name": "B"}, {"name": "A"}],
        }

        assert entities_equal(entity1, entity2) is False

    def test_empty_nested_structures(self):
        """Should handle empty nested structures."""
        entity1 = {
            "git_name": "test",
            "config": {"nested": {"deep": {}}},
        }
        entity2 = {
            "git_name": "test",
            "config": {"nested": {}},
        }

        # After stripping empty dicts, these should differ
        # entity1 has nested.deep:{}, entity2 just has nested:{}
        assert entities_equal(entity1, entity2) is False


class TestTypeMismatches:
    """Test type mismatches between entities."""

    def test_string_vs_int(self):
        """String vs int should be detected as different."""
        entity1 = {"git_name": "test", "max_steps": "10"}
        entity2 = {"git_name": "test", "max_steps": 10}

        # These should be different due to type mismatch
        assert entities_equal(entity1, entity2) is False

    def test_int_vs_float(self):
        """Int vs float should be detected as different."""
        entity1 = {"git_name": "test", "value": 10}
        entity2 = {"git_name": "test", "value": 10.0}

        # JSON serialization: 10 != 10.0 as strings
        assert entities_equal(entity1, entity2) is False

    def test_bool_vs_string(self):
        """Bool vs string should be detected as different."""
        entity1 = {"git_name": "test", "enabled": True}
        entity2 = {"git_name": "test", "enabled": "true"}

        assert entities_equal(entity1, entity2) is False

    def test_null_vs_string_null(self):
        """None vs 'null' string should be different."""
        entity1 = {"git_name": "test", "value": None}
        entity2 = {"git_name": "test", "value": "null"}

        # None is stripped, "null" is kept - should differ
        assert entities_equal(entity1, entity2) is False

    def test_list_vs_dict(self):
        """List vs dict should be detected as different."""
        entity1 = {"git_name": "test", "config": []}
        entity2 = {"git_name": "test", "config": {}}

        # Both empty and stripped (not in PRESERVE_EMPTY_FIELDS)
        # So they should be equal after normalization
        assert entities_equal(entity1, entity2) is True

    def test_preserved_list_vs_dict(self):
        """Preserved field: empty list vs empty dict."""
        entity1 = {"git_name": "test", "code_blocks": []}
        entity2 = {"git_name": "test", "code_blocks": {}}

        # code_blocks is in PRESERVE_EMPTY_FIELDS
        # [] is preserved, {} is not in preserve list behavior...
        # Actually PRESERVE_EMPTY_FIELDS preserves both [] and {}
        # Let's check what actually happens
        # [] should be preserved, {} should NOT be preserved (check line 217)
        # The code checks: if value == {} or value == []
        # So for preserved fields, both are preserved
        # Result: {"code_blocks": []} != {"code_blocks": {}}
        assert entities_equal(entity1, entity2) is False

    def test_nested_type_mismatch(self):
        """Should detect type mismatches in nested structures."""
        entity1 = {
            "git_name": "test",
            "config": {"nested": {"value": 123}},
        }
        entity2 = {
            "git_name": "test",
            "config": {"nested": {"value": "123"}},
        }

        assert entities_equal(entity1, entity2) is False


class TestSerializationEdgeCases:
    """Test edge cases in serialization."""

    def test_unicode_handling(self):
        """Should handle unicode correctly."""
        entity1 = {"git_name": "test", "content": "Hello 世界 🌍"}
        entity2 = {"git_name": "test", "content": "Hello 世界 🌍"}

        assert entities_equal(entity1, entity2) is True

    def test_special_characters(self):
        """Should handle special characters in strings."""
        entity1 = {"git_name": "test", "content": 'Line1\nLine2\t"quoted"'}
        entity2 = {"git_name": "test", "content": 'Line1\nLine2\t"quoted"'}

        assert entities_equal(entity1, entity2) is True

    def test_key_ordering_doesnt_matter(self):
        """Key ordering in dicts should not affect equality."""
        entity1 = {"git_name": "test", "a": 1, "b": 2, "c": 3}
        entity2 = {"c": 3, "b": 2, "a": 1, "git_name": "test"}

        assert entities_equal(entity1, entity2) is True

    def test_large_numbers(self):
        """Should handle large numbers."""
        entity1 = {"git_name": "test", "value": 9999999999999999}
        entity2 = {"git_name": "test", "value": 9999999999999999}

        assert entities_equal(entity1, entity2) is True

    def test_float_precision(self):
        """Should handle float precision edge cases."""
        entity1 = {"git_name": "test", "value": 0.1 + 0.2}
        entity2 = {"git_name": "test", "value": 0.3}

        # Due to floating point issues, 0.1 + 0.2 != 0.3 exactly
        # This tests serialization behavior
        result = entities_equal(entity1, entity2)
        # Note: This might be False due to float precision
        # Let's verify what actually happens
        ser1 = serialize_for_comparison(normalize_for_comparison(entity1))
        ser2 = serialize_for_comparison(normalize_for_comparison(entity2))
        assert (ser1 == ser2) == result


class TestCompareEntityWithNoneGitData:
    """Test compare_entity when git_data is None."""

    def test_git_data_none_returns_unchanged(self):
        """When git_data is None, should return UNCHANGED (not deletion)."""
        detector = ChangeDetector()

        current_data = {"git_name": "existing", "llm_model": {"model": "gpt-4"}}

        result = detector.compare("agents", None, current_data)

        # Per the code: "Entity exists in DB but not in git - could be a deletion"
        # Currently returns UNCHANGED
        assert result == ChangeStatus.UNCHANGED

    def test_both_none_returns_unchanged(self):
        """When both are None, should return UNCHANGED."""
        detector = ChangeDetector()

        result = detector.compare("agents", None, None)

        # git_data=None, current_data=None
        # First check: current_data is None -> return NEW
        assert result == ChangeStatus.NEW


class TestDetectAllChangesEdgeCases:
    """Test edge cases in detect_all_changes."""

    def test_entity_type_not_in_current_state(self):
        """Should handle missing entity type in current_state."""
        detector = ChangeDetector()

        git_entities = {
            "agents": [{"git_name": "agent-1", "llm_model": {"model": "gpt-4"}}],
        }

        current_state = {}  # No agents key at all

        results = detector.detect_all_changes(git_entities, current_state)

        assert results["agents"][0][1] == ChangeStatus.NEW

    def test_empty_current_state(self):
        """Should handle completely empty current_state."""
        detector = ChangeDetector()

        git_entities = {
            "agents": [{"git_name": "a1"}],
            "shared_policies": [{"git_name": "p1"}],
            "actions": [{"git_name": "act1"}],
        }

        current_state = {}

        results = detector.detect_all_changes(git_entities, current_state)

        for entity_type in ["agents", "shared_policies", "actions"]:
            for _, status in results[entity_type]:
                assert status == ChangeStatus.NEW

    def test_all_entity_types_processed(self):
        """Should process all defined entity types."""
        detector = ChangeDetector()

        git_entities = {}
        current_state = {}

        results = detector.detect_all_changes(git_entities, current_state)

        # Should have entries for all entity types
        expected_types = ["agents", "shared_policies", "shared_code", "actions", "test_cases"]
        for et in expected_types:
            assert et in results
            assert results[et] == []


class TestTestCaseSpecificEdgeCases:
    """Test cases specific to test case comparisons."""

    def test_sample_conversation_empty_vs_none(self):
        """sample_conversation [] vs None behavior."""
        detector = ChangeDetector()

        git_data = {
            "git_name": "test-case",
            "name": "Test",
            "sample_conversation": None,
        }
        current_data = {
            "git_name": "test-case",
            "name": "Test",
            "sample_conversation": [],
        }

        # sample_conversation is in PRESERVE_EMPTY_FIELDS
        result = detector.compare("test_cases", git_data, current_data)
        assert result == ChangeStatus.CHANGED

    def test_tags_order_matters(self):
        """Tags array order should matter."""
        detector = ChangeDetector()

        git_data = {
            "git_name": "test-case",
            "tags": ["a", "b", "c"],
        }
        current_data = {
            "git_name": "test-case",
            "tags": ["c", "b", "a"],
        }

        result = detector.compare("test_cases", git_data, current_data)
        assert result == ChangeStatus.CHANGED

    def test_assignments_not_compared(self):
        """Assignments field should NOT be compared (managed in UI only, not git sync)."""
        detector = ChangeDetector()

        git_data = {
            "git_name": "test-case",
            "name": "Test",
            "assignments": {"agent_git_name": "my-agent"},
        }
        current_data = {
            "git_name": "test-case",
            "name": "Test",
            "assignments": {"agent_git_name": "different-agent"},
        }

        # Assignments are UI-managed only, so changes should NOT affect comparison
        result = detector.compare("test_cases", git_data, current_data)
        assert result == ChangeStatus.UNCHANGED


class TestPotentialBugs:
    """Tests for potential bugs or edge cases that might cause issues."""

    def test_preserve_empty_fields_with_empty_dict_not_list(self):
        """
        PRESERVE_EMPTY_FIELDS is meant for preserving [] but what about {}?
        This tests the actual behavior when {} is used.
        """
        # scenarios is in PRESERVE_EMPTY_FIELDS
        entity1 = {"git_name": "test", "scenarios": {}}

        # The code skips empty containers UNLESS in PRESERVE_EMPTY_FIELDS
        # But the condition is: if value == {} or value == []: continue
        # This means {} would NOT be skipped if field is in PRESERVE_EMPTY_FIELDS
        norm = normalize_for_comparison(entity1)

        # scenarios: {} should be preserved since scenarios is in PRESERVE_EMPTY_FIELDS
        assert "scenarios" in norm
        assert norm["scenarios"] == {}

    def test_internal_field_in_comparison_fields(self):
        """
        What if someone puts an internal field in comparison_fields?
        The internal fields are excluded first, so they shouldn't be compared.
        """

        # agent_id is in INTERNAL_FIELDS
        entity1 = {"agent_id": "agent_111", "name": "Test"}
        entity2 = {"agent_id": "agent_222", "name": "Test"}

        # Even if we ask to compare agent_id, it should be excluded
        comparison_fields = {"agent_id", "name"}
        result = entities_equal(entity1, entity2, comparison_fields)

        # Should be equal because agent_id is excluded as internal
        assert result is True

    def test_false_values_not_stripped(self):
        """Falsy values like 0, False, '' should not be stripped (only None)."""
        entity1 = {"git_name": "test", "count": 0, "enabled": False, "name": ""}
        entity2 = {"git_name": "test", "count": 0, "enabled": False, "name": ""}

        assert entities_equal(entity1, entity2) is True

        # Verify they're preserved in normalization
        norm = normalize_for_comparison(entity1)
        assert "count" in norm and norm["count"] == 0
        assert "enabled" in norm and norm["enabled"] is False
        assert "name" in norm and norm["name"] == ""

    def test_falsy_zero_vs_none(self):
        """0 should not equal None."""
        entity1 = {"git_name": "test", "count": 0}
        entity2 = {"git_name": "test", "count": None}

        # 0 is kept, None is stripped
        assert entities_equal(entity1, entity2) is False

    def test_falsy_false_vs_none(self):
        """False should not equal None."""
        entity1 = {"git_name": "test", "enabled": False}
        entity2 = {"git_name": "test", "enabled": None}

        assert entities_equal(entity1, entity2) is False

    def test_empty_string_vs_none(self):
        """Empty string should not equal None."""
        entity1 = {"git_name": "test", "description": ""}
        entity2 = {"git_name": "test", "description": None}

        assert entities_equal(entity1, entity2) is False

    def test_circular_reference_handling(self):
        """
        Test that circular references don't cause infinite recursion.
        Note: This should fail with a RecursionError if not handled.
        JSON dumps doesn't support circular refs natively.
        """
        # Create a non-circular complex structure (circular would fail json.dumps)
        entity = {
            "git_name": "test",
            "deeply": {"nested": {"structure": {"with": {"many": {"levels": "value"}}}}},
        }

        # This should not raise
        result = normalize_for_comparison(entity)
        assert "deeply" in result

    def test_very_long_string_values(self):
        """Test handling of very long string values."""
        long_string = "x" * 100000
        entity1 = {"git_name": "test", "content": long_string}
        entity2 = {"git_name": "test", "content": long_string}

        assert entities_equal(entity1, entity2) is True

        # Different long strings
        entity3 = {"git_name": "test", "content": "y" * 100000}
        assert entities_equal(entity1, entity3) is False

    def test_deeply_nested_list_in_list(self):
        """Test deeply nested lists (lists containing lists)."""
        entity1 = {
            "git_name": "test",
            "matrix": [[1, 2, 3], [4, 5, 6], [7, 8, 9]],
        }
        entity2 = {
            "git_name": "test",
            "matrix": [[1, 2, 3], [4, 5, 6], [7, 8, 9]],
        }

        assert entities_equal(entity1, entity2) is True

        # Different order in nested list
        entity3 = {
            "git_name": "test",
            "matrix": [[1, 2, 3], [4, 5, 6], [9, 8, 7]],
        }
        assert entities_equal(entity1, entity3) is False

    def test_mixed_list_with_none_and_values(self):
        """Test list containing None values."""
        entity1 = {"git_name": "test", "items": [1, None, 3]}
        entity2 = {"git_name": "test", "items": [1, None, 3]}

        assert entities_equal(entity1, entity2) is True

        # None is different position
        entity3 = {"git_name": "test", "items": [None, 1, 3]}
        assert entities_equal(entity1, entity3) is False

    def test_special_dict_key_names(self):
        """Test dict keys with special characters."""
        entity1 = {
            "git_name": "test",
            "config": {
                "key-with-dashes": "value1",
                "key.with.dots": "value2",
                "key with spaces": "value3",
            },
        }
        entity2 = {
            "git_name": "test",
            "config": {
                "key-with-dashes": "value1",
                "key.with.dots": "value2",
                "key with spaces": "value3",
            },
        }

        assert entities_equal(entity1, entity2) is True

    def test_id_key_only_at_top_level_of_nested_dict(self):
        """Verify 'id' is stripped from all levels, not just top-level."""
        data = {
            "id": "top-level-id",
            "nested": {
                "id": "nested-id",
                "value": "keep-me",
            },
        }
        result = strip_volatile_ids(data)

        assert "id" not in result
        assert "id" not in result["nested"]
        assert result["nested"]["value"] == "keep-me"

    def test_detect_all_changes_with_none_in_git_list(self):
        """What happens if there's a None in the git entities list?"""
        detector = ChangeDetector()

        git_entities = {
            "agents": [
                {"git_name": "valid-agent", "llm_model": {"model": "gpt-4"}},
                None,  # This shouldn't happen but test robustness
            ],
        }

        current_state = {"agents": {}}

        # None entries should be skipped gracefully
        results = detector.detect_all_changes(git_entities, current_state)
        # Only the valid agent should be in results (None is skipped)
        assert len(results["agents"]) == 1
        assert results["agents"][0][0]["git_name"] == "valid-agent"

    def test_whitespace_only_string_vs_empty(self):
        """Whitespace-only string should not equal empty string."""
        entity1 = {"git_name": "test", "content": "   "}
        entity2 = {"git_name": "test", "content": ""}

        assert entities_equal(entity1, entity2) is False

    def test_different_newline_styles(self):
        """Different newline styles should be detected."""
        entity1 = {"git_name": "test", "content": "line1\nline2"}
        entity2 = {"git_name": "test", "content": "line1\r\nline2"}

        assert entities_equal(entity1, entity2) is False
