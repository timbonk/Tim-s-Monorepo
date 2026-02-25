from typing import List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from .constants import DEFAULT_MAX_FILES, MAX_GDRIVE_FILES


class HumanTranscriptRecord(BaseModel):
    ticket_medium: Literal["chat", "voice", "email"]
    human_transcript: str = Field(..., min_length=1)
    id: Optional[str] = None
    external_conversation_id: Optional[str] = None

    @model_validator(mode="after")
    def validate_one_identifier(self):
        if not self.id and not self.external_conversation_id:
            raise ValueError(
                "Either 'id' or 'external_conversation_id' must be provided"
            )
        return self


class IngestionJobRequest(BaseModel):
    org_id: str
    ndjson: str


class IngestionResult(BaseModel):
    success: bool = True
    total: int = 0
    updated: int = 0
    failed: int = 0
    errors: List[str] = Field(default_factory=list)

    def add_error(self, msg: str):
        self.errors.append(msg)
        self.failed += 1
        self.success = False


class GDriveIngestionRequest(BaseModel):
    org_id: str
    folder_id: str
    max_files: int = Field(default=DEFAULT_MAX_FILES, ge=1, le=MAX_GDRIVE_FILES)
