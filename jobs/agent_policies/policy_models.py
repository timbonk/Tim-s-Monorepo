from __future__ import annotations

from enum import StrEnum
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field
from shared.schemas.tools import AuthHeader, ExecutableCode

from agent_policies.policy_utils import extract_top_level_variable_names
from logger import GlobalLogger


class PublishSharedPolicyRequest(BaseModel):
    """Request to compute and persist version.computed for a shared policy version."""
    template_id: str
    version_id: str
    org_id: str
    policy_type: str  # e.g., 'SCENARIO'
    blocks_snapshot: BlockNote
    runtime_condition_expr: str = ""

class BlockNoteMarkdownType(StrEnum):
    PARAGRAPH = "paragraph"
    HEADING = "heading"
    BULLET_LIST_ITEM = "bulletListItem"
    NUMBERED_LIST_ITEM = "numberedListItem"
    CHECKLIST_ITEM = "checklistItem"
    TABLE = "table"
    TABLE_CONTENT = "tableContent"
    ACTION = "action"
    COMMENT = "comment"
    MENTION = "mention"

class BlockNoteMarkdown(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    type: BlockNoteMarkdownType
    props: Dict[str, Any] = dict()
    content: list | str | dict = ""
    children: List[Dict[str, Any]] = []

    @property
    def is_empty(self) -> bool:
        return not self.content and not self.children
    
    @property
    def markdown(self) -> str:
        return BlockNote.process_block(self, 0)

    @staticmethod
    def _normalize_text(text: str) -> str:
        """Return a normalized representation of the provided string suitable for fuzzy comparison."""
        if not text:
            return ""
        # Replace newlines with spaces and collapse multiple spaces
        normalized_text = text.replace("\n", " ")
        normalized_text = " ".join(normalized_text.split())
        # Remove leading list characters that may be introduced by markdown rendering (e.g. "* ", "• ")
        if normalized_text.startswith("* "):
            normalized_text = normalized_text.replace("* ", "", 1)
        if normalized_text.startswith("• "):
            normalized_text = normalized_text.replace("• ", "", 1)
        return normalized_text

    def find_block_id_by_text(self, text: str) -> Optional[str]:
        """Recursively search this block and all of its children for a block whose markdown contains
        the provided text. The search prefers the most deeply-nested match (children are evaluated
        before their parent).
        
        Args:
            text: The exact text snippet to search for.
        Returns:
            The ID of the matching BlockNoteMarkdown or None if not found.
        """
        target_normalized = self._normalize_text(text)

        # Depth-first search – check children first for more specific matches
        for child_dict in self.children or []:
            try:
                if isinstance(child_dict, BlockNoteMarkdown):
                    child_block = child_dict
                else:
                    child_block = BlockNoteMarkdown(**child_dict)  # type: ignore[arg-type]
            except Exception:
                # In case of malformed data just skip this child
                continue
            match_id = child_block.find_block_id_by_text(text)
            if match_id:
                return match_id

        # If no child matched, check the current block
        self_normalized = self._normalize_text(self.markdown)
        if target_normalized and target_normalized in self_normalized:
            return self.id

        return None

class BlockNote(BaseModel):
    name: str = Field(description="file name of file") # file name
    blocks: List[BlockNoteMarkdown]

    @property
    def markdown(self) -> str:
        """
        Convert a BlockNote object to markdown text.
        """
        markdown = f"File Name: {self.name}\n\n"
        
        # Process top-level blocks
        for block in self.blocks:
            # Skip empty blocks
            if block.is_empty:
                continue
            
            # Process the block and its children recursively
            block_markdown = self.process_block(block, 0)
            markdown += block_markdown
        
        # Remove any trailing whitespace and return
        return markdown.rstrip()

    @staticmethod
    def process_block(block: BlockNoteMarkdown, indent_level: int) -> str:
        """
        Recursively process a block and its children with proper indentation.
        
        Args:
            block: The block to process
            indent_level: Current indentation level (0 for top-level)
            
        Returns:
            (markdown_text, updated_code_block_state)
        """
        result = ""
        indent = "   " * indent_level  # 3 spaces per indent level

        # Process the content to extract text with any styling
        text = BlockNote.process_content(block.content)
        
        # Handle different block types with proper indentation
        if block.type == BlockNoteMarkdownType.PARAGRAPH:
            # Check if this is an indented paragraph (likely part of a list)
            if text.startswith("   -"):
                result += f"{indent}{text}\n"
            else:
                result += f"{indent}{text}\n\n"
        
        elif block.type == BlockNoteMarkdownType.HEADING:
            level = block.props.get("level", 1)
            result += f"{indent}{'#' * level} {text}\n\n"
            
        elif block.type == BlockNoteMarkdownType.BULLET_LIST_ITEM:
            # Add bullet point with proper indentation
            result += f"{indent}• {text}\n"
            
        elif block.type == BlockNoteMarkdownType.NUMBERED_LIST_ITEM:
            # Convert to bullet list item to prevent llm from speaking lists
            result += f"{indent}- {text}\n"
            
        elif block.type == BlockNoteMarkdownType.CHECKLIST_ITEM:
            is_checked = block.props.get("checked", False)
            checkbox = "[x]" if is_checked else "[ ]"
            result += f"{indent}{checkbox} {text}\n"
        
        elif block.type == BlockNoteMarkdownType.COMMENT:
            # Ignore all comments
            pass

        elif block.type == BlockNoteMarkdownType.ACTION:
            # Actions are handled inside of other blocks. They are not stand alone
            GlobalLogger.warning("BlockNote: Action block found. This should never happen.")
            pass

        elif block.type == BlockNoteMarkdownType.MENTION:
            # Mentions are handled inside of other blocks. They are not stand alone
            GlobalLogger.warning("BlockNote: Mention block found. This should never happen.")
            pass

        elif block.type == BlockNoteMarkdownType.TABLE_CONTENT or block.type == BlockNoteMarkdownType.TABLE:
            # Convert table content to markdown
            result += BlockNote.process_table(block.content, indent_level)
        
        else:
            # Catch all for unknown block types
            GlobalLogger.warning(f"BlockNote: Unknown block type which is not handled: {block.type}")
            pass

        # Now recursively process all children with increased indent level
        if block.children:
            # Process each child block with increased indentation
            for child in block.children:
                child_markdown = BlockNote.process_block(BlockNoteMarkdown(**child), indent_level + 1)
                result += child_markdown
        
        return result

    @staticmethod
    def process_content(content: list | str | dict) -> str:
        """
        Process the content array to extract text with styles.
        """
        if not content:
            return ""
        
        if isinstance(content, str):
            return content
        
        elif isinstance(content, dict):
            # Use string in case of nested objects
            return str(content.get("text", ""))

        elif isinstance(content, list):
            result = ""
            for item in content:

                # If content is a string, add it to the result
                if isinstance(item, str):
                    result += item
                    continue

                # If content is a dict, handle nested links 
                elif isinstance(item, dict):

                    if "text" in item:
                        result += item.get("text", "")
                        continue

                    # Handle links
                    elif "href" in item:
                        url = item.get("href", "")
                        link_text = item.get("content", [{}])[0].get("text", "")

                        # Add links in format [Link text](URL)
                        result += f"[{link_text}]({url})"
                        continue

                    # Handle actions
                    elif item.get("type", "") == BlockNoteMarkdownType.ACTION:
                        # This will add a tool call with `tool_name()`
                        action_name = item.get("props", {}).get("actionName", "")
                        result += f" `{action_name}()` "
                        continue

                    # Handle mentions / interpolations
                    elif item.get("type", "") == BlockNoteMarkdownType.MENTION:
                        # Normalize mentions to Jinja-style placeholders.
                        variable_name = item.get("props", {}).get("mention", "")
                        result += f"{{{{ {variable_name} }}}}"
                        continue

                    else:
                        # Catch all for unknown keys in dict
                        GlobalLogger.warning(f"BlockNote: Unknown key in dict item which is not handled: {item}")
                        result += str(item)
                        continue
                    
                else:
                    # Catch all for unknown item types
                    GlobalLogger.warning(f"BlockNote: Unknown dict item type which is not handled: {item}")
                    result += str(item)
                    continue

        else:
            # Catch all for unknown item types
            GlobalLogger.warning(f"BlockNote: Unknown item (likely list) type which is not handled: {item}")
            result += str(item)


            # Not currently handling styles
        
        return result

    @staticmethod
    def process_table(table_content: dict, indent_level: int) -> str:
        """
        Convert a tableContent json object to a markdown table string.
        """
        # Check if the table content is valid
        if not table_content or not isinstance(table_content, dict):
            return ""

        # Get all rows from the table content
        rows = table_content.get("rows", [])
        if not rows:
            return ""

        # Calculate indentation based on the current level
        indent = "   " * indent_level  # Keep the same indent convention (3 spaces per level)

        # Helper function to extract text from a cell
        def _cell_text(cell: dict) -> str:
            return BlockNote.process_content(cell.get("content", "")) if isinstance(cell, dict) else str(cell)

        # Get the header cells from the first row
        header_cells = rows[0].get("cells", []) if rows else []
        header_texts = [_cell_text(c) for c in header_cells]

        # Start building markdown table
        md_lines = []
        if header_texts:
            # Create the header row
            header_line = f"{indent}| " + " | ".join(header_texts) + " |"
            # Create the separator row (dashes under each header)
            separator_line = f"{indent}| " + " | ".join(["---"] * len(header_texts)) + " |"
            md_lines.extend([header_line, separator_line])

        # Process all data rows (skipping the header row)
        for row in rows[1:]:
            # Extract text from each cell in the row
            cell_texts = [_cell_text(c) for c in row.get("cells", [])]
            # Format the row as a markdown table row
            row_line = f"{indent}| " + " | ".join(cell_texts) + " |"
            md_lines.append(row_line)

        # Combine all lines with newlines and add extra blank line after table
        return "\n".join(md_lines) + "\n\n"

class AgentPolicyType(BaseModel):
    id: str
    scenarios: List[BlockNote]
    supporting_docs: List[BlockNote]
    rules: BlockNote
    brand: BlockNote
    overrides: BlockNote

    @property
    def all_public_block_notes(self) -> List[BlockNote]:
        return [*self.scenarios, *self.supporting_docs, self.rules, self.brand]

class AgentType(StrEnum):
    CHAT = "CHAT"
    VOICE = "VOICE"
    REASONING = "REASONING"

class TransferReason(BaseModel):
    """Represents a reason for transferring a conversation to a human agent."""
    name: str 
    description: str = ""
    phone_number: str = ""

class Status(StrEnum):
    LIVE = "LIVE"
    DRAFT = "DRAFT"
    ARCHIVED = "ARCHIVED"

class LLMActionModel(BaseModel):
    id: str
    name: str
    description: str = ""
    
    # creator details
    org_id: str
    user_id: str
    team_id: Optional[str] = None
    
    # granular details
    method: str  # GET, POST, PUT, DELETE
    url: Optional[str] = None
    headers: List[AuthHeader] = []  # Store as [{key: string, value: string}]
    input_schema: Dict[str, Any] = dict()
    
    status: Status = Status.DRAFT
    tested: bool = False

class PolicyUpdateRequest(BaseModel):
    old_policy: Optional[AgentPolicyType] = None
    new_policy: AgentPolicyType
    current_system_prompt: str
    agent_id: str
    org_id: str
    org_name: str
    agent_type: AgentType
    variable_store_schema: dict
    transfer_reasons: Optional[List[TransferReason]] = None
    actions: List[LLMActionModel] = []
    executable_code_blocks: List[ExecutableCode] = []
    sectional_config_enabled: bool = False

    @property
    def executable_code_names(self) -> List[str]:
        return [code.name for code in self.executable_code_blocks if code.is_active]
    
    @property
    def action_names(self) -> List[str]:
        return [action.name for action in self.actions]
    
    @property
    def variable_names(self) -> List[str]:
        return extract_top_level_variable_names(self.variable_store_schema)

class SystemPromptStatus(StrEnum):
    PROCESSING = "processing"
    COMPLETED = "completed"
    COMPLETED_SEEN = "completed_seen"
    ERROR = "error"
    NONE = "none"

class ContradictionStatus(StrEnum):
    PROCESSING = "processing"
    COMPLETED = "completed"
    ERROR = "error"
    NONE = "none"

class PolicyChange(BaseModel):
    """
    Represents a change in a policy section with the corresponding diff.
    """
    section_name: str
    new_content: Optional[BlockNote] = None
    diff_text: str = ""
    was_removed: bool = False

class ContradictingFact(BaseModel):
    scenario_name: str = Field(description="The exact name of the scenario that contains the contradiction.")
    exact_string_match: str = Field(description="The exact string that is a contradiction.")

class ContradictingFactBlockNote(ContradictingFact):
    block_note_id: str = Field(description = "ID of the block note which contains the text with the contradiction")    

class ContradictionResponse(BaseModel):
    contradiction: str = Field(description="The contradiction found in the policies.")
    contradicting_facts: List[ContradictingFact] = Field(description="The facts that are contradicting each other.")

class BlockNoteContradictionResponse(ContradictionResponse):
    """Extends ContradictionResponse to use ContradictingFactBlockNote instead of ContradictingFact"""
    contradicting_facts: List[ContradictingFactBlockNote] = Field(description="The facts that are contradicting each other with their block note IDs.")

class PolicyContradiction(BaseModel):
    contradictions: List[ContradictionResponse] = Field(description="The contradictions found in the policies.")
    confusion_rating: int = Field(description="The rating of the confusion of the system prompt.")
    notes: str = Field(description="Succint notes about the contradictions and the confusion rating.")

class BlockNotePolicyContradiction(PolicyContradiction):
    """Extends PolicyContradiction to use BlockNoteContradictionResponse instead of ContradictionResponse"""
    contradictions: List[BlockNoteContradictionResponse] = Field(description="The contradictions found in the policies with their block note IDs.")
    confusion_rating: int = Field(description="The rating of the confusion of the system prompt.")
    notes: str = Field(description="Succint notes about the contradictions and the confusion rating.")

# Sectional prompt models (used by sectional prompt generation)
class ScenarioSection(BaseModel):
    id: str
    name: str
    scenario_prompt: str
    allowed_tools: List[str] = Field(default_factory=list)
    summary: str = ""
    runtime_condition_expr: str = ""


class SystemPromptConfig(BaseModel):
    enabled: bool = Field(default=True, description="Whether sectional prompt config is enabled at runtime")
    base_prompt: str
    always_on_tools: List[str] = Field(default_factory=list)
    scenarios: List[ScenarioSection] = Field(default_factory=list)
    # Scenario classifier model configuration
    classifier_primary_model: str | None = Field(default=None, description="Primary model for scenario classification")
    classifier_backup_model: str | None = Field(default=None, description="Backup model for hedging")
    enable_classifier_hedging: bool = Field(default=True, description="Enable hedging strategy for scenario classification")
    classifier_hedging_delay_ms: int = Field(default=400, description="Delay in milliseconds before firing backup request")