from typing import Union
from agents.types import BlockNoteMarkdown


def extract_block_text(block: BlockNoteMarkdown) -> str:
    """Extract plain text from a BlockNoteMarkdown's content."""
    if not block or not block.content:
        return ""
    
    content = block.content
    
    # Handle string content
    if isinstance(content, str):
        return content
    
    # Handle dict content
    if isinstance(content, dict):
        return str(content.get("text", ""))
    
    # Handle list content
    text_parts = []
    for item in content:
        if isinstance(item, str):
            text_parts.append(item)
        elif isinstance(item, dict):
            # Direct text
            if "text" in item:
                text_parts.append(item.get("text", ""))
            # Nested content
            elif "content" in item and isinstance(item["content"], list):
                for sub in item["content"]:
                    if isinstance(sub, dict) and "text" in sub:
                        text_parts.append(sub.get("text", ""))
    
    return "".join(text_parts) 