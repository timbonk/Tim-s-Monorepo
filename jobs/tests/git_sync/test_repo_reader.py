"""
Tests for git_sync serializers.

Tests the RepoSerializer and base utilities for reading YAML-based entities.
All entities require explicit 'git_name' field - no legacy format support.
"""

import tempfile
from pathlib import Path

import pytest

from git_sync.serializers import RepoSerializer
from git_sync.serializers.base import BaseGitSerializer


# Create a concrete implementation for testing base utilities
class _TestSerializer(BaseGitSerializer):
    @property
    def entity_type(self) -> str:
        return "test"

    def discover(self):
        return []

    def read_one(self, path):
        return {}


class TestSplitFrontmatter:
    """Tests for the split_frontmatter utility in BaseGitSerializer."""

    def setup_method(self):
        """Create a test serializer instance."""
        with tempfile.TemporaryDirectory() as tmp:
            self.serializer = _TestSerializer(Path(tmp))

    def test_parses_valid_frontmatter(self):
        """Should parse YAML frontmatter and return metadata dict and body."""
        markdown = """---
name: Test Policy
policy_type: SCENARIO
---

# Content Here

Some text."""
        frontmatter, body = self.serializer.split_frontmatter(markdown)

        assert frontmatter == {"name": "Test Policy", "policy_type": "SCENARIO"}
        assert "# Content Here" in body

    def test_empty_frontmatter(self):
        """Should return empty dict for empty frontmatter block."""
        markdown = """---
---

# Content"""
        frontmatter, body = self.serializer.split_frontmatter(markdown)

        assert frontmatter == {}
        assert "# Content" in body

    def test_no_frontmatter_returns_none(self):
        """Should return None when content doesn't start with ---."""
        markdown = "# Just Markdown\n\nNo frontmatter here."
        frontmatter, body = self.serializer.split_frontmatter(markdown)

        assert frontmatter is None
        assert body == markdown

    def test_horizontal_rule_in_body_preserved(self):
        """Should preserve --- horizontal rules in body content."""
        markdown = """---
name: Test
---

# Section 1

---

# Section 2"""
        frontmatter, body = self.serializer.split_frontmatter(markdown)

        assert frontmatter == {"name": "Test"}
        assert "---" in body
        assert "# Section 1" in body
        assert "# Section 2" in body

    def test_invalid_yaml_raises_error(self):
        """Should raise ValueError for invalid YAML in frontmatter."""
        markdown = """---
invalid: yaml: content: here
  bad indentation
---

Body"""
        with pytest.raises(ValueError) as exc:
            self.serializer.split_frontmatter(markdown)

        assert "Invalid frontmatter YAML" in str(exc.value)

    def test_non_dict_frontmatter_raises_error(self):
        """Should raise ValueError if frontmatter is not a dict."""
        markdown = """---
- list
- item
---

Body"""
        with pytest.raises(ValueError) as exc:
            self.serializer.split_frontmatter(markdown)

        assert "Frontmatter must be a YAML mapping" in str(exc.value)

    def test_empty_string_returns_none(self):
        """Should return None for empty string input."""
        frontmatter, body = self.serializer.split_frontmatter("")

        assert frontmatter is None
        assert body == ""

    def test_unclosed_frontmatter_returns_none(self):
        """Should return None if frontmatter is never closed."""
        markdown = """---
name: Test
This never closes"""
        frontmatter, body = self.serializer.split_frontmatter(markdown)

        assert frontmatter is None
        assert body == markdown

    def test_yaml_document_end_marker(self):
        """Should accept ... as alternative frontmatter closing marker."""
        markdown = """---
name: Test
...

Body content"""
        frontmatter, body = self.serializer.split_frontmatter(markdown)

        assert frontmatter == {"name": "Test"}
        assert "Body content" in body

    def test_indented_separator_in_block_scalar_not_matched(self):
        """Should not match indented --- inside YAML block scalars as closing delimiter."""
        markdown = """---
name: Test Policy
comment: |
  This is a multi-line comment.
  ---
  The above line should NOT close the frontmatter.
---

Body content here."""
        frontmatter, body = self.serializer.split_frontmatter(markdown)

        assert frontmatter["name"] == "Test Policy"
        assert "multi-line comment" in frontmatter["comment"]
        assert "should NOT close" in frontmatter["comment"]
        assert "Body content here" in body


class TestSharedActionsImport:
    """Tests for RepoSerializer's shared/actions.py import."""

    def test_imports_shared_actions(self):
        """Should import actions from shared/actions.py."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            # Create shared/actions.py
            shared_dir = repo_dir / "shared"
            shared_dir.mkdir(parents=True)
            (shared_dir / "__init__.py").write_text('"""Shared resources."""\n')
            (shared_dir / "actions.py").write_text('''"""Shared actions."""
from giga import api

get_user = api(
    name="get_user",
    url="https://api.example.com/user",
    description="Get user info",
    method="GET",
)

create_order = api(
    name="create_order",
    url="https://api.example.com/orders",
    description="Create a new order",
    method="POST",
)
''')

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["actions"]) == 2
            names = {a["name"] for a in result["actions"]}
            assert names == {"get_user", "create_order"}

    def test_handles_missing_shared_actions(self):
        """Should return empty list if shared/actions.py doesn't exist."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert result["actions"] == []

    def test_handles_broken_shared_actions(self):
        """Should gracefully handle syntax errors in shared/actions.py."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            # Create shared/actions.py with syntax error
            shared_dir = repo_dir / "shared"
            shared_dir.mkdir(parents=True)
            (shared_dir / "actions.py").write_text("this is not valid python !!!@#$")

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            # Should return empty list, not crash
            assert result["actions"] == []


class TestSchemaConversion:
    """Tests for Pydantic → JSON Schema conversion with nullable types."""

    def test_optional_string_converts_to_nullable_type(self):
        """Should convert Optional[str] to type: ["string", "null"]."""
        from giga.schema_utils import clean_pydantic_schema

        # Simulate Pydantic's anyOf output for Optional[str]
        pydantic_schema = {
            "type": "object",
            "properties": {
                "optional_field": {
                    "anyOf": [
                        {"type": "string"},
                        {"type": "null"}
                    ],
                    "default": None,
                    "description": "An optional string field"
                }
            }
        }

        result = clean_pydantic_schema(pydantic_schema)

        # Should convert to nullable type
        assert result["properties"]["optional_field"]["type"] == ["string", "null"]
        assert result["properties"]["optional_field"]["default"] is None
        assert result["properties"]["optional_field"]["description"] == "An optional string field"

    def test_required_string_stays_string_type(self):
        """Should keep non-optional strings as type: "string"."""
        from giga.schema_utils import clean_pydantic_schema

        pydantic_schema = {
            "type": "object",
            "properties": {
                "required_field": {
                    "type": "string",
                    "description": "A required string field"
                }
            },
            "required": ["required_field"]
        }

        result = clean_pydantic_schema(pydantic_schema)

        # Should stay as string
        assert result["properties"]["required_field"]["type"] == "string"
        assert "default" not in result["properties"]["required_field"]
