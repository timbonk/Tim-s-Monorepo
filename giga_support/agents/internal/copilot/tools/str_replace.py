from typing import Optional, List
from typing import Dict, Any
import traceback
from agents.types import PolicyDiff, BlockNoteMarkdown
from agents.models import AgentPolicy
from logger import Backend

from .utils.block_text import extract_block_text
from .utils.file_locator import find_file_blocks
from .utils.block_operations import create_replacement_block, style_block_as_removed
from .utils.model_updater import get_update_blocks_in_model


def str_replace(
    agent_policy_model: AgentPolicy,
    file: str,
    new_string: str,
    old_string: Optional[str] = None,
    rewrite: bool = False,
) -> str:
    """
    Replace a string inside a BlockNote file with another string by creating a PolicyDiff.
    
    The function searches for *old_string* inside *file* (BlockNote name). If found, a new
    BlockNoteMarkdown containing *new_string* is inserted directly below the original block.
    A PolicyDiff is created and stored on the AgentPolicy.diffs field. If the file or text is
    not found, an error message is returned so the calling LLM can adjust and retry.
    
    Note: This operation is only allowed on draft agents (version 0.0).
    """
    try:
        # Check if agent is in draft mode
        try:
            agent = agent_policy_model.agent
            if not agent.is_draft:
                return f"Error: Only draft agents allowed. Agent v{agent.version} is not draft."
        except Exception as e:
            Backend.error(f"str_replace: Could not check agent draft status: {e}, traceback: {traceback.format_exc()}")
            # Continue if we can't check status (backwards compatibility)
        
        # Get policy data
        agent_policy = agent_policy_model.to_pydantic()
        
        # Find the file
        blocks, section_name, section_index = find_file_blocks(
            agent_policy_model, agent_policy, file
        )
        
        if blocks is None:
            return f"Error: File '{file}' not found."
        
        if not blocks:
            return f"Error: File '{file}' has no content."
        
        # Handle full file rewrite when requested
        if rewrite:
            # Validate each block to ensure it has a string ID (BlockNoteMarkdown generates one if missing)
            old_ids: List[str] = []
            for blk in blocks:
                try:
                    block_obj = BlockNoteMarkdown.model_validate(blk)
                except Exception as e:
                    Backend.warning(
                        f"str_replace.rewrite: Failed to parse block for ID extraction in file {file}: {e}"
                    )
                    # Skip blocks that cannot be validated
                    continue

                # Ensure the original dict carries the generated/validated id
                blk["id"] = block_obj.id
                old_ids.append(block_obj.id)

            # Validate that at least one block was successfully parsed
            if not old_ids:
                return f"Error: All blocks in file '{file}' failed validation. Cannot perform rewrite."

            # Mark existing blocks as removed (red styling) for diff purposes
            for blk in blocks:
                style_block_as_removed(blk)

            # Create new block with the replacement content (instead of sending markdown to client)
            new_block = create_replacement_block(blocks[0] if blocks else {}, "", new_string)

            # Insert the new block after the removed blocks
            blocks.append(new_block)

            # Determine file name and folder based on section type
            if section_name in ["scenarios", "supporting_docs"]:
                # For scenarios and supporting_docs, use the original file name and section_name as folder
                diff_file = file
                diff_folder = f"policy/{section_name}"
            else:
                # For single sections like rules, brand, use section_name as file and "policy" as folder
                diff_file = section_name
                diff_folder = "policy"

            # Create diff with blocks (no markdown sent to client)
            diff = PolicyDiff(
                old_block_ids=old_ids,
                new_block_ids=[new_block["id"]],
                file=diff_file,
                folder=diff_folder,
            )
            current_diffs = agent_policy_model.diffs or []
            current_diffs.append(diff.model_dump(mode="json"))
            agent_policy_model.diffs = current_diffs

            # Persist the update to the model
            update_fields = get_update_blocks_in_model(
                agent_policy_model, blocks, section_name, section_index
            )
            agent_policy_model.save(update_fields=update_fields)

            return f"Success: File '{file}' rewritten."
        
        # Ensure old_string is provided for non-rewrite operations
        if old_string is None:
            return "Error: 'old_string' must be provided when rewrite is False."
        
        # Find and replace text (iterate backwards to avoid index shifting issues)
        for i in range(len(blocks) - 1, -1, -1):
            raw_block = blocks[i]
            try:
                block_obj = BlockNoteMarkdown.model_validate(raw_block)
            except Exception as e:
                Backend.warning(f"Failed to parse block at index {i} in file {file}: {e}")
                continue
            
            block_text = extract_block_text(block_obj)
            
            if old_string in block_text:
                # Style old block as removed
                style_block_as_removed(raw_block)
                
                # Create and insert new block (safe to insert when iterating backwards)
                new_block = create_replacement_block(raw_block, old_string, new_string)
                blocks.insert(i + 1, new_block)
                
                # Determine file name and folder based on section type
                if section_name in ["scenarios", "supporting_docs"]:
                    # For scenarios and supporting_docs, use the original file name and section_name as folder
                    diff_file = file
                    diff_folder = f"policy/{section_name}"
                else:
                    # For single sections like rules, brand, use section_name as file and "policy" as folder
                    diff_file = section_name
                    diff_folder = "policy"

                # Create diff entry
                diff = PolicyDiff(
                    old_block_ids=[block_obj.id],
                    new_block_ids=[new_block["id"]],
                    file=diff_file,
                    folder=diff_folder,
                )

                # Add diff to model
                current_diffs = agent_policy_model.diffs or []
                current_diffs.append(diff.model_dump(mode="json"))
                agent_policy_model.diffs = current_diffs
                
                # Update blocks and save
                update_fields = get_update_blocks_in_model(
                    agent_policy_model, blocks, section_name, section_index
                )
                agent_policy_model.save(update_fields=update_fields)
                
                return f"Success: Text replaced in '{file}'."
        
        return f"Error: Text '{old_string}' not found in '{file}'."
        
    except Exception as exc:
        Backend.error(f"Error in str_replace: {exc}, traceback: {traceback.format_exc()}")
        return f"Error: {exc}"

def get_executable_code_block(policy_backend_url: str, copilot_secret: str) -> dict:
    """ExecutableCode-like dict for 'str_replace' (internal Copilot).

    policy_backend_url and copilot_secret are required and embedded in the code body.
    """
    description = (
        "Search for an exact text line inside a policy file and replace it (or rewrite the whole file when the 'rewrite' flag is true). "
        "When not rewriting, a new line is inserted immediately below the original. A PolicyDiff entry is recorded so changes can be reviewed.\n\n"
        "INTERNAL ONLY: This executable block calls the Django Tools API using a bearer copilot_secret and policy_backend_url injected by the server."
    )
    input_schema = {
        "type": "object",
        "additionalProperties": True,
        "properties": {
            "file": {
                "type": "string",
                "description": "Name of the policy file (BlockNote name) to modify.",
            },
            "new_string": {
                "type": "string",
                "description": "Entire markdown replacement when rewrite=true or the new text to insert when rewrite=false.",
            },
            "old_string": {
                "type": "string",
                "description": "Only needed when rewrite=false. The exact string to look for inside the file.",
            },
            "rewrite": {
                "type": "boolean",
                "description": "Set true to overwrite the whole file with new_string.",
            },
        },
        "required": ["file", "new_string"]
    }
    # Embed constants directly when provided via factory args (mandatory)
    code = f"""
# Required: agent_id, file, new_string. URL/secret embedded below.
COPILOT_SECRET = {copilot_secret!r}
POLICY_BACKEND_URL = {policy_backend_url!r}

if not agent_id:
    return {{
        "assistant_message": "Error: agent_id not found in store; cannot authenticate Copilot Tools.",
        "store_updates": {{}},
    }}

if not file or not new_string:
    return {{
        "assistant_message": "Error: 'file' and 'new_string' are required.",
        "store_updates": {{}},
    }}

url = f"{{POLICY_BACKEND_URL}}/agents/tools/str_replace"
headers = {{
    "Authorization": f"Bearer {{COPILOT_SECRET}}",
    "Content-Type": "application/json",
}}
# Handle optional parameters with proper defaults
_rewrite = locals().get("rewrite", False)  # Default to False
_old_string = locals().get("old_string")

# Validate: old_string is required when rewrite is False
if not _rewrite and _old_string is None:
    return {{
        "assistant_message": "Error: 'old_string' is required when rewrite is False.",
        "store_updates": {{}},
    }}

payload = {{
    "agent_id": agent_id,
    "file": file,
    "new_string": new_string,
    "rewrite": bool(_rewrite),
}}
if _old_string is not None:
    payload["old_string"] = _old_string

try:
    timeout = httpx.Timeout(15.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, json=payload, headers=headers)
        if resp.status_code == 200:
            data = resp.json()
            msg = data.get("message") or "Success: change applied."
            has_policy_changes = bool(data.get("has_policy_changes", True))
            return {{
                "assistant_message": msg,
                "store_updates": {{"has_policy_changes": has_policy_changes}},
            }}
        try:
            err = resp.json().get("error")
        except Exception:
            err = resp.text
        return {{
            "assistant_message": f"Error: Tools API responded with {{resp.status_code}}: {{err}}",
            "store_updates": {{}},
        }}
except Exception as e:
    return {{
        "assistant_message": f"Error calling Tools API: {{str(e)}}",
        "store_updates": {{}},
    }}
"""
    return {
        "name": "str_replace",
        "description": description,
        "input_schema": input_schema,
        "code": code,
        "is_active": True,
    }
