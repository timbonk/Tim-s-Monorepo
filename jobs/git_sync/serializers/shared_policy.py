"""
Shared Policy Serializer - Handles reading AND writing shared policy entities.

Shared policies are reusable policy documents that can be referenced by multiple agents.
They live in shared/policies/ as markdown files with YAML frontmatter.

Supported structures:
- Flat files: shared/policies/my-policy.md
- Nested folders: shared/policies/category/my-policy.md

Entity Identifier
-----------------
Shared policies use `git_name` as their identifier. The git_name:
- Must be unique within the organization
- Is used as the filename ({git_name}.md)
- Should be URL-safe (lowercase, hyphens, no spaces)

Example: git_name="refund-policy" -> shared/policies/refund-policy.md
"""

from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from git_sync.serializers.base import BaseGitSerializer, discover_files, require_git_name
from git_sync.serializers.constants import DEFAULT_POLICY_TYPE, POLICIES_SUBDIR, SHARED_DIR
from logger import GlobalLogger

if TYPE_CHECKING:
    from git_sync.repo_writer import BlockNoteConversion


class SharedPolicySerializer(BaseGitSerializer[Dict[str, Any]]):
    """
    Serializer for shared policy entities.

    Discovers shared policies by scanning all *.md files under shared/policies/.
    """

    @property
    def entity_type(self) -> str:
        return "shared_policy"

    def discover(self) -> List[Path]:
        """
        Discover all shared policy markdown files.

        Scans recursively for all *.md files under shared/policies/,
        skipping hidden and __dunder__ directories.

        Returns:
            List of paths to policy markdown files
        """
        policies_dir = self.repo_root / SHARED_DIR / POLICIES_SUBDIR
        policy_paths = discover_files(policies_dir, [".md"])
        GlobalLogger.info(f"Discovered {len(policy_paths)} shared policies")
        return policy_paths

    def read_one(
        self,
        policy_path: Path,
        preconverted: Optional[Dict[Path, Dict]] = None,
        skip_blocknote: bool = False,
    ) -> Dict[str, Any]:
        """
        Read a single shared policy from the filesystem.

        Args:
            policy_path: Path to the shared policy markdown file
            preconverted: Optional dict mapping file paths to pre-converted BlockNote dicts.
                          If provided, uses batch-converted data instead of spawning subprocess.
            skip_blocknote: If True, do not run markdown-to-BlockNote conversion.

        Returns:
            Serialized shared policy data
        """
        if not policy_path.exists():
            raise ValueError(f"shared policy markdown not found: {policy_path}")

        content = self.read_text(policy_path)
        frontmatter, body = self.split_frontmatter(content)

        if frontmatter is None:
            raise ValueError(f"shared policy missing frontmatter in {policy_path}")

        git_name = require_git_name(frontmatter, policy_path, "shared policy frontmatter")

        # Get BlockNote from preconverted dict or convert via subprocess
        if preconverted is not None and policy_path in preconverted:
            blocknote = preconverted[policy_path]
        elif skip_blocknote:
            blocknote = None
        else:
            blocknote = self.markdown_to_blocknote(policy_path, strip_frontmatter=True)

        return {
            "git_name": git_name,
            "name": frontmatter.get("name", git_name),
            "policy_type": frontmatter.get("policy_type", DEFAULT_POLICY_TYPE),
            "description": frontmatter.get("description", ""),
            "runtime_condition_expr": frontmatter.get("runtime_condition_expr", ""),
            "blocks_snapshot": blocknote or {"blocks": []},
        }

    # =========================================================================
    # Write Operations
    # =========================================================================

    def write_one(self, data: Dict[str, Any], output_dir: Path) -> "BlockNoteConversion":
        """
        Prepare a shared policy for writing to the filesystem.

        Returns a BlockNoteConversion for batch markdown processing.
        The orchestrator collects all conversions and executes them in a single
        Node.js call for performance.

        Args:
            data: Shared policy data dict with git_name, name, blocks_snapshot, etc.
            output_dir: Repository root directory

        Returns:
            BlockNoteConversion for batch processing
        """
        from git_sync.repo_writer import BlockNoteConversion

        policy_name = data["name"]
        policy_git_name = data["git_name"]
        policies_dir = output_dir / SHARED_DIR / POLICIES_SUBDIR
        policies_dir.mkdir(parents=True, exist_ok=True)

        # Find existing file by git_name and update in place (preserves user's directory organization)
        existing = list(policies_dir.rglob(f"{policy_git_name}.md"))
        output_path = existing[0] if existing else policies_dir / f"{policy_git_name}.md"

        # Clean up old format files (policy.yaml, blocks_snapshot.md)
        legacy_dir = policies_dir / policy_git_name
        legacy_files = [legacy_dir / "policy.yaml", legacy_dir / "blocks_snapshot.md"]

        frontmatter = {
            "policy_type": data.get("policy_type"),
            "name": policy_name,
            "git_name": policy_git_name,
            "description": data.get("description", ""),
            "runtime_condition_expr": data.get("runtime_condition_expr") or None,
        }
        frontmatter = {k: v for k, v in frontmatter.items() if v is not None}

        return BlockNoteConversion(
            data=data.get("blocks_snapshot", {}),
            output_path=output_path,
            frontmatter=frontmatter,
            legacy_files=legacy_files or None,
        )
