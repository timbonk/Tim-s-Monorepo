from enum import StrEnum
from typing import Optional, Literal
from pydantic import BaseModel, Field

class CustomFieldType(StrEnum):
    STRING = "string"
    SELECTOR = "selector"
    NUMBER = "number"
    BOOLEAN = "boolean"
    OBJECT = "object"

class AttachmentScope(StrEnum):
    TEAM = "TEAM"
    TEMPLATE = "TEMPLATE"
    AGENT = "AGENT"
