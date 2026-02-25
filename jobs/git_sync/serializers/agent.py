"""
Agent Serializer - Handles reading AND writing agent entities.

Agents consist of:
- agent.yaml: Configuration (git_name, name, type, model, etc.)
- agent.py: Python code with hooks and code blocks
- policies/: Markdown policy files
- schemas.py: Pydantic schema files (optional)
- apis.py: API action definitions (optional, read-only)

Entity Identifier
-----------------
Agents use `git_name` as their identifier. The git_name:
- Must be unique within the organization
- Is used as the directory name (agents/{git_name}/)
- Should be URL-safe (lowercase, hyphens, no spaces)

Example: git_name="support-agent" -> agents/support-agent/

Note: Discovery is handled by YAMLScanner (K8s-style). This serializer
only handles processing once an agent.yaml is found.
"""

from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from git_sync.constants import AGENT_EXTENDED_CONFIG_FIELDS, FIELD_TO_FILE_MAPPING
from git_sync.schema_converter import pydantic_file_to_json_schema
from git_sync.serializers.base import BaseGitSerializer, require_git_name
from git_sync.serializers.codegen import (
    escape_string,
    generate_pydantic_class,
    generate_variable_annotations,
    is_valid_python_identifier,
    schema_to_params,
    to_class_name,
)
from git_sync.serializers.constants import (
    AGENT_PY,
    AGENT_YAML,
    APIS_PY,
    DEFAULT_AGENT_TYPE,
    DEFAULT_VERSION,
    DOCS_DIR,
    POLICIES_DIR,
    SCENARIOS_DIR,
    STANDARD_POLICIES,
)
from logger import GlobalLogger

if TYPE_CHECKING:
    from git_sync.repo_writer import BlockNoteConversion


class AgentSerializer(BaseGitSerializer[Dict[str, Any]]):
    """
    Serializer for agent entities.

    Handles reading agent.py, policies, schemas, and apis.py from an agent directory.
    Discovery is delegated to YAMLScanner - this class only processes individual agents.
    """

    @property
    def entity_type(self) -> str:
        return "agent"

    def discover(self) -> List[Path]:
        """
        Not used - discovery is handled by YAMLScanner.

        Returns empty list since agents are discovered via YAML scanning,
        not directory scanning.
        """
        return []

    def read_one(
        self,
        agent_dir: Path,
        yaml_data: Optional[Dict] = None,
        preconverted: Optional[Dict[Path, Dict]] = None,
        skip_blocknote: bool = False,
    ) -> Dict[str, Any]:
        """
        Read a single agent from the filesystem.

        Args:
            agent_dir: Path to the agent directory (contains agent.yaml, agent.py, etc.)
            yaml_data: Pre-loaded YAML data (optional, will load from agent.yaml if not provided)
            preconverted: Optional dict mapping file paths to pre-converted BlockNote dicts.
                          If provided, uses batch-converted data instead of spawning subprocesses.
            skip_blocknote: If True, do not run markdown-to-BlockNote conversion.

        Returns:
            Serialized agent data ready for import
        """
        if yaml_data is None:
            agent_yaml = agent_dir / AGENT_YAML
            if not agent_yaml.exists():
                raise ValueError(f"{AGENT_YAML} not found in {agent_dir}")
            yaml_data = self.read_yaml(agent_yaml)

        git_name = require_git_name(yaml_data, agent_dir / AGENT_YAML, "agent.yaml")

        # Extract llm config as ModelConfig format (Django expects dict with model + reasoning_effort)
        llm_config = yaml_data.get("llm", {})

        agent_data = {
            "kind": "agent",
            "git_name": git_name,
            "name": yaml_data.get("name", git_name),
            "description": yaml_data.get("description", ""),
            "agent_type": yaml_data.get("agent_type", DEFAULT_AGENT_TYPE),
            "voice_config": yaml_data.get("voice_config", {}),
            "version": yaml_data.get("version", DEFAULT_VERSION),
            "shared_policies": yaml_data.get("shared_policies", []),
            "_source_path": str(agent_dir / AGENT_YAML),
        }

        # Add llm_model as full ModelConfig dict (only if model value is truthy)
        if isinstance(llm_config, dict) and llm_config.get("model"):
            agent_data["llm_model"] = {
                "model": llm_config.get("model"),
                "reasoning_effort": llm_config.get("reasoning_effort"),
                "verbosity": llm_config.get("verbosity"),
            }

        # Read boosted_words and extended config fields from YAML
        if "boosted_words" in yaml_data:
            agent_data["boosted_words"] = yaml_data["boosted_words"]

        for field in AGENT_EXTENDED_CONFIG_FIELDS:
            if field == "initialization_schema":
                continue  # Handled by _load_schemas
            if field in yaml_data:
                agent_data[field] = yaml_data[field]

        # Load agent.py hooks/code blocks
        agent_py = agent_dir / AGENT_PY
        if agent_py.exists():
            hooks = self._load_agent_py(agent_py, agent_dir)

            # agent.use() in agent.py is the source of truth for shared code refs
            if hooks.get("shared_code_refs"):
                hooks["shared_code"] = self._transform_shared_code_refs(
                    hooks["shared_code_refs"], agent_dir
                )
                hooks.pop("shared_code_refs", None)

            agent_data.update(hooks)

        # Load policies (use preconverted data if available, otherwise spawn subprocess)
        agent_data["policies"] = self._load_policies(
            agent_dir,
            yaml_data,
            preconverted,
            skip_blocknote=skip_blocknote,
        )

        # Load schemas
        schemas = self._load_schemas(agent_dir, yaml_data)
        agent_data.update(schemas)

        # Load actions from apis.py
        apis_py = agent_dir / APIS_PY
        if apis_py.exists():
            agent_data["actions"] = yaml_data.get("actions", [])
            agent_data["_actions_from_apis"] = self._load_apis_py(apis_py, agent_dir)

        return agent_data

    def _load_agent_py(self, agent_py: Path, agent_dir: Path) -> Dict[str, Any]:
        """Load hooks and code blocks from agent.py."""
        with self.python_import_context(agent_dir):
            module = self.load_python_module(agent_py)
            agent = getattr(module, "agent", None)
            if agent and hasattr(agent, "to_dict"):
                return agent.to_dict()
            GlobalLogger.warning(f"No 'agent' variable with to_dict() found in {agent_py}")
        return {}

    def _transform_shared_code_refs(
        self, shared_code_refs: List[Dict], agent_dir: Path
    ) -> List[Dict[str, Any]]:
        """
        Transform shared_code_refs from agent.to_dict() to shared_code format for Django.

        Args:
            shared_code_refs: List of refs from agent.to_dict() with name and source_path
            agent_dir: Path to agent directory (for resolving relative paths)

        Returns:
            List of shared_code entries resolved by name only (preferred)
        """
        shared_code = []
        for ref in shared_code_refs:
            code_name = ref.get("name") or ""
            source_path = ref.get("source_path") or ""

            if not code_name and source_path:
                code_name = Path(source_path).name

            if not code_name:
                GlobalLogger.warning("Shared code reference missing name; skipping")
                continue

            entry = {"name": code_name}
            if ref.get("version"):
                entry["version"] = ref.get("version")

            shared_code.append(entry)
            GlobalLogger.info(f"Shared code ref: name={code_name}")

        return shared_code

    def collect_policy_paths(self, agent_dir: Path, config: Dict) -> List[Path]:
        """
        Collect all policy markdown paths that need conversion.

        This mirrors _load_policies() but returns paths instead of converting.
        Used for batch conversion optimization.

        Args:
            agent_dir: Path to the agent directory
            config: Agent configuration dict (from agent.yaml)

        Returns:
            List of paths to markdown files that need conversion
        """
        paths = []
        policy_config = config.get("policies", {})
        policies_dir = agent_dir / POLICIES_DIR

        # Standard policies
        for name in STANDARD_POLICIES:
            path = policy_config.get(name)
            full_path = (agent_dir / path) if path else (policies_dir / f"{name}.md")
            if full_path.exists():
                paths.append(full_path)

        # Docs (supporting documentation)
        docs_dir = policies_dir / DOCS_DIR
        if docs_dir.exists():
            paths.extend(sorted(docs_dir.glob("*.md")))

        # Scenarios
        scenarios_dir = policies_dir / SCENARIOS_DIR
        if scenarios_dir.exists():
            paths.extend(sorted(scenarios_dir.glob("*.md")))

        return paths

    def _load_policies(
        self,
        agent_dir: Path,
        config: Dict,
        preconverted: Optional[Dict[Path, Dict]] = None,
        skip_blocknote: bool = False,
    ) -> Dict[str, Any]:
        """
        Load policy markdown files.

        Args:
            agent_dir: Path to the agent directory
            config: Agent configuration dict (from agent.yaml)
            preconverted: Optional dict mapping file paths to pre-converted BlockNote dicts.
                          If provided, uses batch-converted data instead of spawning subprocesses.
            skip_blocknote: If True, do not run markdown-to-BlockNote conversion.

        Returns:
            Policies dict ready for agent_data
        """
        policies = {}
        policy_config = config.get("policies", {})
        policies_dir = agent_dir / POLICIES_DIR

        def get_blocknote(path: Path) -> Optional[Dict]:
            """Get BlockNote from preconverted dict or convert via subprocess."""
            if preconverted is not None and path in preconverted:
                return preconverted[path]
            if skip_blocknote:
                return None
            return self.markdown_to_blocknote(path)

        # Standard policies
        for name in STANDARD_POLICIES:
            path = policy_config.get(name)
            full_path = (agent_dir / path) if path else (policies_dir / f"{name}.md")

            if full_path.exists():
                blocknote = get_blocknote(full_path)
                if blocknote:
                    policies[name] = blocknote

        # Docs (supporting documentation)
        docs_dir = policies_dir / DOCS_DIR
        if docs_dir.exists():
            policies["supporting_docs"] = [
                bn for p in sorted(docs_dir.glob("*.md"))
                if (bn := get_blocknote(p))
            ]

        # Scenarios
        scenarios_dir = policies_dir / SCENARIOS_DIR
        if scenarios_dir.exists():
            policies["scenarios"] = [
                bn for p in sorted(scenarios_dir.glob("*.md"))
                if (bn := get_blocknote(p))
            ]

        return policies

    def _load_schemas(self, agent_dir: Path, config: Dict) -> Dict[str, Any]:
        """Load Pydantic schemas and convert to JSON Schema."""
        schemas = {}
        schema_config = config.get("schemas")

        if schema_config is None:
            return schemas

        # Handle string (single file) or dict (mapping)
        if isinstance(schema_config, str):
            # Single schema file with both Variables and InitializationSchema
            full_path = agent_dir / schema_config
            if full_path.exists():
                code = full_path.read_text(encoding="utf-8")
                var_schema = pydantic_file_to_json_schema(code, "Variables")
                if var_schema:
                    schemas["variable_store_schema"] = var_schema
                init_schema = pydantic_file_to_json_schema(code, "InitializationSchema")
                if init_schema:
                    schemas["initialization_schema"] = init_schema

        elif isinstance(schema_config, dict):
            # Dict mapping schema types to files
            # Class names are fixed conventions, not derived from filename
            for schema_name, result_key, class_name in [
                ("variables", "variable_store_schema", "Variables"),
                ("initialization", "initialization_schema", "InitializationSchema"),
            ]:
                path = schema_config.get(schema_name)
                if path:
                    full_path = agent_dir / path
                    if full_path.exists():
                        code = full_path.read_text(encoding="utf-8")
                        schema = pydantic_file_to_json_schema(code, class_name)
                        if schema:
                            schemas[result_key] = schema

        return schemas

    def _load_apis_py(self, apis_py: Path, agent_dir: Path) -> List[Dict]:
        """Load actions from apis.py."""
        with self.python_import_context(agent_dir):
            try:
                module = self.load_python_module(apis_py)
                actions = []
                for name in dir(module):
                    obj = getattr(module, name)
                    # ApiAction instances have to_dict() and method attributes
                    if hasattr(obj, "to_dict") and hasattr(obj, "method"):
                        actions.append(obj.to_dict())
                return actions
            except Exception as e:
                GlobalLogger.error(f"Failed to load {apis_py}: {e}")
        return []

    # =========================================================================
    # Write Operations
    # =========================================================================

    def write_one(
        self,
        data: Dict[str, Any],
        output_dir: Path,
        shared_code_lookup: Dict[str, str],
        action_name_to_symbol: Dict[str, str],
        shared_policy_lookup: Dict[str, str],
    ) -> List["BlockNoteConversion"]:
        """
        Write a single agent to the filesystem.

        Creates:
        - agents/{git_name}/agent.yaml
        - agents/{git_name}/agent.py
        - agents/{git_name}/schemas.py (if schemas exist)
        - agents/{git_name}/policies/*.md (returned as BlockNoteConversions)

        Args:
            data: Agent data dict from export
            output_dir: Repository root directory
            shared_code_lookup: Dict mapping shared_code template_id -> sanitized code name
            action_name_to_symbol: Dict mapping action name -> symbol name
            shared_policy_lookup: Dict mapping template_id -> policy git_name

        Returns:
            List of BlockNoteConversion objects for policy files (batch processed)
        """

        agent_git_name = data["git_name"]
        agent_dir = output_dir / "agents" / agent_git_name
        agent_dir.mkdir(parents=True, exist_ok=True)

        # Collect policy conversions (don't write yet - batch processed)
        policy_conversions = self._export_agent_policies(data, agent_dir)

        # Export schemas.py with Pydantic models
        self._export_agent_schemas(data, agent_dir)

        # Export agent.py with decorated hooks and code blocks
        self._export_agent_py(
            data,
            agent_dir,
            shared_code_lookup,
            action_name_to_symbol,
        )

        # Build and export agent.yaml
        agent_yaml = self._build_agent_yaml(data, shared_policy_lookup)
        self._dump_yaml(agent_yaml, agent_dir / AGENT_YAML)

        GlobalLogger.info(f"Wrote agent '{data['name']}' ({agent_git_name}) to {agent_dir}")
        return policy_conversions

    def _export_agent_policies(
        self, data: Dict[str, Any], agent_dir: Path
    ) -> List["BlockNoteConversion"]:
        """Prepare agent policies for conversion to Markdown."""
        from git_sync.repo_writer import BlockNoteConversion

        policy_dir = agent_dir / POLICIES_DIR
        policy_dir.mkdir(parents=True, exist_ok=True)

        policies = data.get("policies", {})
        brand_filename = FIELD_TO_FILE_MAPPING.get("brand", "brand.md")

        conversions = [
            BlockNoteConversion(data=policies.get("rules", {}), output_path=policy_dir / "rules.md"),
            BlockNoteConversion(data=policies.get("brand", {}), output_path=policy_dir / brand_filename),
            BlockNoteConversion(data=policies.get("overrides", {}), output_path=policy_dir / "overrides.md"),
        ]

        for idx, doc in enumerate(policies.get("supporting_docs") or []):
            conversions.append(BlockNoteConversion(
                data=doc,
                output_path=policy_dir / DOCS_DIR / f"{doc.get('name', f'document_{idx}')}.md",
            ))

        for idx, scenario in enumerate(policies.get("scenarios") or []):
            conversions.append(BlockNoteConversion(
                data=scenario,
                output_path=policy_dir / SCENARIOS_DIR / f"{scenario.get('name', f'scenario_{idx}')}.md",
            ))

        return conversions

    def _export_agent_schemas(self, data: Dict[str, Any], agent_dir: Path) -> None:
        """Export all agent schemas to a single consolidated schemas.py file."""
        variable_store_schema = data.get("variable_store_schema")
        initialization_schema = data.get("initialization_schema")
        code_blocks_with_schemas = [
            block for block in data.get("code_blocks", [])
            if block.get("input_schema", {}).get("properties")
        ]

        # Only create schemas.py if there's at least one schema
        if not (variable_store_schema or initialization_schema or code_blocks_with_schemas):
            return

        lines = [
            '"""',
            'Agent Schemas',
            '',
            'This file contains all Pydantic schemas for the agent:',
            '- Variables: Global variable store schema',
            '- InitializationSchema: Schema for initialization values',
            '- *InputSchema: Input schemas for code blocks',
            '"""',
            '',
            'from typing import Any, Dict, List, Literal, Optional',
            'from pydantic import BaseModel, Field',
            '',
        ]

        if variable_store_schema:
            lines.append('')
            lines.append('# --- Variable Store Schema ---')
            lines.append('# Defines the global variables available throughout the conversation.')
            lines.append('')
            lines.append(generate_pydantic_class(variable_store_schema, 'Variables'))

        if initialization_schema:
            lines.append('')
            lines.append('# --- Initialization Schema ---')
            lines.append('# Defines the values passed at conversation start.')
            lines.append('')
            lines.append(generate_pydantic_class(initialization_schema, 'InitializationSchema'))

        if code_blocks_with_schemas:
            lines.append('')
            lines.append('# --- Code Block Input Schemas ---')
            lines.append('# Define the input parameters for each code block.')
            for block in code_blocks_with_schemas:
                block_name = block.get("name", "unnamed")
                class_name = to_class_name(block_name) + "InputSchema"
                schema = block.get("input_schema", {})
                lines.append('')
                lines.append(generate_pydantic_class(
                    schema, class_name, docstring=f'Input schema for {block_name} code block.'
                ))

        content = '\n'.join(lines) + '\n'
        (agent_dir / "schemas.py").write_text(content, encoding="utf-8")

    def _export_agent_py(
        self,
        data: Dict[str, Any],
        agent_dir: Path,
        shared_code_lookup: Dict[str, str],
        action_name_to_symbol: Dict[str, str],
    ) -> None:
        """Export agent.py with decorated hooks and code blocks."""
        from git_sync.serializers.codegen import sanitize_python_identifier

        agent_name = data["name"]
        variable_store_schema = data.get("variable_store_schema")
        has_variable_store = bool(variable_store_schema)
        has_post_conversation = bool(data.get("post_conversation_code", "").strip())
        has_initialization = bool(data.get("initialization_schema"))

        # Resolve shared code to names
        shared_code_names = []
        shared_code_list = data.get("shared_code", [])
        for sc in shared_code_list:
            resolved_name = None
            if isinstance(sc, dict):
                template_id = sc.get("template_id")
                if template_id and shared_code_lookup.get(template_id):
                    resolved_name = shared_code_lookup[template_id]
                elif sc.get("name"):
                    resolved_name = sanitize_python_identifier(sc.get("name"))
            elif isinstance(sc, str):
                resolved_name = sanitize_python_identifier(sc)

            if resolved_name and is_valid_python_identifier(resolved_name):
                if resolved_name not in shared_code_names:
                    shared_code_names.append(resolved_name)

        # Collect code blocks that have input schemas
        code_blocks_with_schemas = [
            block for block in data.get("code_blocks", [])
            if block.get("input_schema", {}).get("properties")
        ]

        has_any_schema = has_variable_store or has_initialization or code_blocks_with_schemas

        lines = [
            '"""',
            f'Agent: {agent_name}',
            f'Description: {data.get("description", "")}',
            '"""',
            '',
            '# Default imports available in code blocks',
            'import json',
            'import httpx',
            'import asyncio',
            'from typing import Any, Optional',
            '',
            'from giga import Agent, CodeBlockResult, logger',
        ]

        if has_post_conversation:
            lines.append('from giga.types import ResolutionResult, Analysis, Event, CallData')

        for name in shared_code_names:
            lines.append(f'from shared.code.{name} import {name}')

        # Import shared actions used by this agent
        action_refs = data.get("actions", []) or []
        action_symbols = []
        for action_ref in action_refs:
            symbol = self._resolve_action_symbol(action_ref, action_name_to_symbol)
            if symbol and symbol not in action_symbols:
                action_symbols.append(symbol)
        if action_symbols:
            lines.append(f'from shared.actions import {", ".join(action_symbols)}')

        if has_any_schema:
            schema_imports = []
            if has_variable_store:
                schema_imports.append('Variables')
            if has_initialization:
                schema_imports.append('InitializationSchema')
            for block in code_blocks_with_schemas:
                schema_imports.append(to_class_name(block["name"]) + "InputSchema")
            lines.append(f'from schemas import {", ".join(schema_imports)}')

        # Runtime-provided globals (available in all code blocks at runtime)
        lines.append('secrets: dict  # Team secrets - use secrets.get("KEY_NAME")')
        lines.append('')

        lines.append('')
        if has_variable_store:
            lines.append(f'agent = Agent(name="{agent_name}", config="agent.yaml", store=Variables)')
        else:
            lines.append(f'agent = Agent(name="{agent_name}", config="agent.yaml")')

        if shared_code_names:
            lines.append(f'agent.use({", ".join(shared_code_names)})')

        for action_ref in action_refs:
            symbol = self._resolve_action_symbol(action_ref, action_name_to_symbol)
            if not symbol:
                continue
            is_available = action_ref.get("is_available_to_llm", True)
            lines.append(f'agent.register_action({symbol}, is_available_to_llm={is_available})')

        if has_variable_store and variable_store_schema.get("properties"):
            lines.append('')
            lines.append('# --- Variable Store ---')
            lines.append('# Global variables available throughout the conversation.')
            lines.append('# These annotations provide IDE intellisense for code blocks.')
            lines.extend(generate_variable_annotations(variable_store_schema))
            lines.append('# --- End Variable Store ---')

        lines.append('')

        # Add hooks with decorators
        hooks = [
            ("initialization", "initialization_code", "initialization_values", "Runs at conversation start."),
            ("preprocessing", "preprocessing_code", "message", "Runs before each LLM call."),
            ("postprocessing", "postprocessing_code", "message", "Runs after each LLM response."),
            ("post_conversation", "post_conversation_code",
             "store_updates: dict, resolution_result: ResolutionResult, analysis: Analysis, tags: list[str], custom_fields: list, call_data: CallData, events: list[Event]",
             "Runs when conversation ends."),
        ]

        for decorator_name, field_name, params, docstring in hooks:
            code = data.get(field_name, "")
            if code and code.strip():
                lines.append('')
                lines.append(f'@agent.{decorator_name}')
                lines.append(f'async def {decorator_name}({params}):')
                lines.append(f'    """{docstring}"""')
                for line in code.split('\n'):
                    lines.append(f'    {line}' if line.strip() else '')

        # Add code blocks with decorators
        for block in data.get("code_blocks", []):
            name = block.get("name", "unnamed_block")
            description = block.get("description", "")
            is_active = block.get("is_active", True)
            timeout_ms = block.get("timeout_ms", 30000)
            code = block.get("code", "pass")
            input_schema = block.get("input_schema", {})

            params = schema_to_params(input_schema) or ""
            has_input_schema = bool(input_schema.get("properties"))
            input_schema_class = to_class_name(name) + "InputSchema" if has_input_schema else None

            lines.append('')
            lines.append('@agent.code_block(')
            lines.append(f'    description="{escape_string(description)}",')
            lines.append(f'    is_active={is_active},')
            lines.append(f'    timeout_ms={timeout_ms},')
            if input_schema_class:
                lines.append(f'    input_schema={input_schema_class},')
            lines.append(')')
            lines.append(f'async def {name}({params}) -> dict:')

            if code and code.strip():
                for line in code.split('\n'):
                    lines.append(f'    {line}' if line.strip() else '')
            else:
                lines.append('    pass')

        content = '\n'.join(lines)
        (agent_dir / AGENT_PY).write_text(content, encoding="utf-8")

    def _build_agent_yaml(
        self,
        data: Dict[str, Any],
        shared_policy_lookup: Dict[str, str],
    ) -> Dict[str, Any]:
        """Build agent.yaml content from agent data."""
        policies = data.get("policies", {})
        brand_filename = FIELD_TO_FILE_MAPPING.get("brand", "brand.md")

        # Convert shared_policies from template_ids to git_names
        shared_policies_raw = data.get("shared_policies", []) or []
        shared_policies_slugs = []
        for sp in shared_policies_raw:
            if isinstance(sp, dict):
                git_name = sp.get("git_name")
                template_id = sp.get("template_id")
                if git_name:
                    shared_policies_slugs.append(git_name)
                elif template_id and template_id in shared_policy_lookup:
                    shared_policies_slugs.append(shared_policy_lookup[template_id])
            else:
                shared_policies_slugs.append(sp)

        yaml_data = {
            "kind": "agent",
            "org_id": data.get("org_id"),
            "name": data["name"],
            "git_name": data["git_name"],
            "description": data.get("description"),
            "agent_type": data.get("agent_type", DEFAULT_AGENT_TYPE),
            "status": "DRAFT" if data.get("is_draft") else "PUBLISHED",
            "llm": {k: v for k, v in data.get("llm_model", {}).items() if v is not None},
            "code": AGENT_PY,
            "policies": {
                "rules": f"{POLICIES_DIR}/rules.md",
                "brand": f"{POLICIES_DIR}/{brand_filename}",
                "overrides": f"{POLICIES_DIR}/overrides.md",
                "docs_dir": f"{POLICIES_DIR}/{DOCS_DIR}" if policies.get("supporting_docs") else None,
                "scenarios_dir": f"{POLICIES_DIR}/{SCENARIOS_DIR}" if policies.get("scenarios") else None,
            },
            "schemas": "schemas.py" if (
                data.get("variable_store_schema") or
                data.get("initialization_schema") or
                any(b.get("input_schema", {}).get("properties") for b in data.get("code_blocks", []))
            ) else None,
            "voice_config": data.get("voice_config"),
            "shared_policies": shared_policies_slugs if shared_policies_slugs else None,
            # shared_code is driven by agent.use() in agent.py, not YAML
            "knowledge_base": [],
            "boosted_words": data.get("boosted_words"),
        }

        # Add extended config fields
        for field in AGENT_EXTENDED_CONFIG_FIELDS:
            if field == "initialization_schema":
                continue  # Exported to schemas.py
            yaml_data[field] = data.get(field)

        # Remove None values for cleaner YAML
        return {k: v for k, v in yaml_data.items() if v is not None}

    def _resolve_action_symbol(
        self,
        action_ref: Dict[str, Any],
        action_name_to_symbol: Dict[str, str],
    ) -> Optional[str]:
        """Resolve an action reference to its Python symbol name by name.

        Falls back to generating a symbol from the action name if lookup fails.
        """
        action_name = action_ref.get("name", "")
        if not action_name:
            return None

        # Try lookup first
        symbol = action_name_to_symbol.get(action_name)
        if symbol:
            return symbol

        # Fall back to generating symbol from name (for incremental sync with empty maps)
        from git_sync.serializers.codegen import sanitize_python_identifier
        generated = sanitize_python_identifier(action_name)
        return generated if is_valid_python_identifier(generated) else None
