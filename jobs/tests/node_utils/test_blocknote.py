"""Tests for the blocknote Python wrapper.

These are integration tests that require Node.js and npm to be available.
They set up a temporary directory with the blocknote CLI and test the Python wrapper.
"""

import shutil
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from node_utils.blocknote import (
    MarkdownInput,
    blocks_to_markdown,
    markdown_to_blocks,
    validate_blocks,
)

# Skip all tests if Node.js is not available
pytestmark = pytest.mark.skipif(
    shutil.which("node") is None,
    reason="Node.js not available"
)


@pytest.fixture(scope="module")
def blocknote_cli_path():
    """Set up a temporary directory with the blocknote CLI."""
    # Get paths relative to this test file
    jobs_root = Path(__file__).parent.parent.parent
    node_utils_path = jobs_root / "node_utils"
    workflows_root = jobs_root.parent / "workflows"
    server_blocknote_path = workflows_root / "frontend" / "lib" / "server-blocknote"

    if not server_blocknote_path.exists():
        pytest.skip("server-blocknote not found - run from monorepo root")

    # Create temp directory with the CLI structure
    temp_dir = tempfile.mkdtemp(prefix="blocknote_test_")
    src_dir = Path(temp_dir) / "src"
    src_dir.mkdir()

    try:
        # Copy server-blocknote source to src/
        for item in server_blocknote_path.iterdir():
            if item.is_file() and not item.name.endswith(".spec.ts"):
                shutil.copy(item, src_dir / item.name)

        # Copy node_utils files (package.json, tsconfig.json, cli.ts)
        for item in node_utils_path.iterdir():
            if item.is_file() and item.suffix in (".json", ".ts"):
                shutil.copy(item, Path(temp_dir) / item.name)

        # Install dependencies
        result = subprocess.run(
            ["npm", "install"],
            cwd=temp_dir,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            pytest.skip(f"npm install failed: {result.stderr}")

        yield Path(temp_dir)

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def patched_cli_path(blocknote_cli_path):
    """Patch the CLI path to use our test directory."""
    with patch("node_utils.blocknote.BLOCKNOTE_CLI_PATH", blocknote_cli_path):
        yield blocknote_cli_path


class TestMarkdownToBlocks:
    """Tests for markdown_to_blocks function."""

    def test_simple_heading(self, patched_cli_path):
        results = markdown_to_blocks([MarkdownInput(markdown="# Hello World")])

        assert len(results) == 1
        blocks = results[0]
        assert len(blocks) >= 1
        heading_block = blocks[0]
        assert heading_block["type"] == "heading"
        assert heading_block["props"]["level"] == 1
        assert any(
            c.get("text") == "Hello World"
            for c in heading_block.get("content", [])
            if isinstance(c, dict)
        )

    def test_paragraph(self, patched_cli_path):
        results = markdown_to_blocks([MarkdownInput(markdown="This is a paragraph.")])

        assert len(results) == 1
        blocks = results[0]
        assert len(blocks) >= 1
        para_block = blocks[0]
        assert para_block["type"] == "paragraph"

    def test_batch_multiple_documents(self, patched_cli_path):
        results = markdown_to_blocks([
            MarkdownInput(markdown="# Doc One"),
            MarkdownInput(markdown="# Doc Two"),
            MarkdownInput(markdown="# Doc Three"),
        ])

        assert len(results) == 3
        for i, blocks in enumerate(results, 1):
            assert blocks[0]["type"] == "heading"
            assert any(
                f"Doc {['One', 'Two', 'Three'][i-1]}" in c.get("text", "")
                for c in blocks[0].get("content", [])
                if isinstance(c, dict)
            )

    def test_mention_conversion(self, patched_cli_path):
        results = markdown_to_blocks([
            MarkdownInput(
                markdown="Hello {@user_name}!",
                available_mentions=["user_name"]
            )
        ])

        blocks = results[0]
        # Find the mention in the content
        found_mention = False
        for block in blocks:
            for content in block.get("content", []):
                if isinstance(content, dict) and content.get("type") == "mention":
                    assert content["props"]["mention"] == "user_name"
                    found_mention = True

        assert found_mention, "Mention not found in blocks"


class TestBlocksToMarkdown:
    """Tests for blocks_to_markdown function."""

    def test_roundtrip_heading(self, patched_cli_path):
        original = "# Hello World"
        blocks_list = markdown_to_blocks([MarkdownInput(markdown=original)])
        results = blocks_to_markdown(blocks_list)

        assert len(results) == 1
        assert "Hello World" in results[0]
        assert results[0].strip().startswith("#")

    def test_batch_roundtrip(self, patched_cli_path):
        originals = ["# Doc A", "# Doc B"]
        blocks_list = markdown_to_blocks([MarkdownInput(markdown=m) for m in originals])
        results = blocks_to_markdown(blocks_list)

        assert len(results) == 2
        assert "Doc A" in results[0]
        assert "Doc B" in results[1]


class TestValidateBlocks:
    """Tests for validate_blocks function."""

    def test_valid_blocks(self, patched_cli_path):
        blocks_list = markdown_to_blocks([
            MarkdownInput(markdown="# Valid heading\n\nValid paragraph.")
        ])
        results = validate_blocks(blocks_list)

        assert len(results) == 1
        assert results[0].valid is True
        assert len(results[0].errors) == 0

    def test_invalid_text_color(self, patched_cli_path):
        # Manually construct a block with text color (which doesn't survive markdown)
        blocks_list = [[{
            "type": "paragraph",
            "props": {
                "textColor": "red",
                "backgroundColor": "default",
                "textAlignment": "left",
            },
            "content": [{"type": "text", "text": "Colored text", "styles": {}}],
            "children": [],
        }]]

        results = validate_blocks(blocks_list)

        assert len(results) == 1
        assert results[0].valid is False
        assert any("color" in e.message.lower() for e in results[0].errors)

    def test_batch_validation(self, patched_cli_path):
        blocks_list = markdown_to_blocks([
            MarkdownInput(markdown="# Valid"),
            MarkdownInput(markdown="## Also Valid"),
        ])
        results = validate_blocks(blocks_list)

        assert len(results) == 2
        assert all(r.valid for r in results)
