from pydantic import BaseModel
from enum import StrEnum

class WebhookEndpoint(BaseModel):
    url: str
    headers: dict[str, str]

class Environment(StrEnum):
    PROD = "prod"
    DEV = "dev"

class MessageRole(StrEnum):
    ASSISTANT = "assistant"
    GIGA = "giga" # Only used by Zepto right now