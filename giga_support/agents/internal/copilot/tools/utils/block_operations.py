from typing import Dict, Any
from uuid import uuid4
from agents.types import BlockNoteMarkdown
from .block_text import extract_block_text


def create_replacement_block(original_block: dict, old_text: str, new_text: str) -> dict:
    """Create a new block with replaced text and green styling, preserving existing styles."""
    new_block = original_block.copy()
    new_block["id"] = str(uuid4())

    # Deep copy the original content structure to preserve existing styles
    if isinstance(original_block.get("content"), list) and original_block["content"]:
        new_content = []
        for content_item in original_block["content"]:
            if isinstance(content_item, dict):
                new_content_item = content_item.copy()
                # Update text content - replace text within each individual content item
                if content_item.get("type") == "text" and "text" in content_item:
                    original_text = content_item.get("text", "")
                    # Special case: empty old_text means full replacement (for rewrite=True)
                    new_content_item["text"] = new_text if old_text == "" else original_text.replace(old_text, new_text)
                    # Preserve existing styles and add/update our styling
                    existing_styles = content_item.get("styles", {})
                    new_content_item["styles"] = {
                        **existing_styles,  # Preserve existing styles
                        "textColor": "green",
                        "backgroundColor": "green"
                    }
                new_content.append(new_content_item)
            else:
                new_content.append(content_item)
        new_block["content"] = new_content
    else:
        # Fallback for cases where content structure is different
        block_obj = BlockNoteMarkdown.model_validate(original_block)
        block_text = extract_block_text(block_obj)
        # Special case: empty old_text means full replacement
        final_text = new_text if old_text == "" else block_text.replace(old_text, new_text)
        new_block["content"] = [{
            "type": "text",
            "text": final_text,
            "styles": {
                "textColor": "green",
                "backgroundColor": "green"
            }
        }]

    return new_block


def style_block_as_removed(block: dict) -> None:
    """Apply red styling to a block to indicate it's being replaced, preserving existing styles."""
    if isinstance(block.get("content"), list):
        for content_item in block["content"]:
            if isinstance(content_item, dict) and content_item.get("type") == "text":
                # Preserve existing styles and add/update our styling
                existing_styles = content_item.get("styles", {})
                content_item["styles"] = {
                    **existing_styles,  # Preserve existing styles
                    "textColor": "red",
                    "backgroundColor": "red"
                }