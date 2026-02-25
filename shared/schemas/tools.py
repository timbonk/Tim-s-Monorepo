from typing import Any, Dict, List, Optional

from pydantic import BaseModel, field_validator


class AuthHeader(BaseModel):
    key: str
    value: str


class LogLine(BaseModel):
    """Single line captured from a code-block or tool."""

    level: str
    msg: str

    def to_es(self) -> Dict[str, Any]:
        """Serialize to Elasticsearch-compatible dict."""
        return self.model_dump(mode="json")

    @classmethod
    def from_es(cls, data: Dict[str, Any]) -> "LogLine":
        """Deserialize from Elasticsearch document data."""
        return cls(
            level=str(data.get("level", "INFO")),
            msg=str(data.get("msg", "")),
        )


class ToolLogs(BaseModel):
    name: str
    duration_ms: float
    logs: List[LogLine]
    timestamp: int
    output: str
    success: bool

    @field_validator("output", mode="before")
    @classmethod
    def normalize_output(cls, v):
        if v is None:
            return ""
        return str(v)

    @field_validator("logs", mode="before")
    @classmethod
    def normalize_logs(cls, v):
        if not v:
            return []
        normalized: List[LogLine] = []
        for entry in v:
            if isinstance(entry, LogLine):
                normalized.append(entry)
            elif isinstance(entry, str):
                normalized.append(LogLine(level="INFO", msg=entry))
            elif isinstance(entry, dict):
                normalized.append(LogLine.from_es(entry))
        return normalized

    def to_es(self) -> Dict[str, Any]:
        """Serialize to Elasticsearch-compatible dict."""
        return self.model_dump(mode="json")

    @classmethod
    def from_es(cls, data: Dict[str, Any]) -> "ToolLogs":
        """Deserialize from Elasticsearch document data."""
        output = data.get("output")
        return cls(
            name=data.get("name", "unknown"),
            duration_ms=float(data.get("duration_ms", 0.0)),
            logs=data.get("logs", []),
            timestamp=int(data.get("timestamp", 0)),
            output="" if output is None else str(output),
            success=bool(data.get("success", True)),
        )


class ApiMetricEntry(BaseModel):
    """One entry in the api_metrics list — represents a single tool/API call."""

    name: str
    duration_ms: float
    args: str
    status: str  # "success" | "failure"
    type: Optional[str] = None  # ToolType value; absent for PCC entries


class ExecutableCode(BaseModel):
    """Represents a block of code that can be executed by the agent."""

    code: str
    input_schema: dict  # json schema
    description: str
    is_active: bool
    name: str
    # Optional per-code-block soft backgrounding threshold (in milliseconds) for voice tools
    timeout_ms: Optional[int] = None

    # TODO: This function should recursively remove all fetch_from_store in dicts and lists
    def get_tool_information(self) -> dict:
        tool_properties = {}
        required_keys = []

        if self.input_schema.get("properties"):
            for key, value in self.input_schema["properties"].items():
                if value.get("fetch_from_store"):
                    continue

                tool_properties[key] = value

            for key, value in self.input_schema["properties"].items():
                if key in value.get("required", []) and not value.get("fetch_from_store"):
                    required_keys.append(key)

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": tool_properties,
                    "required": required_keys,
                },
            },
        }
