from pydantic import BaseModel

from typing import Optional

class DiffSection(BaseModel):
    """Represents a single diff section sent from the frontend for commit-message generation."""

    title: str
    description: Optional[str] = ""
    folder: str
    file: str
    section: str
    original: str
    modified: str
    devOnly: bool = False 