"""
Jobs-specific models.

For shared types (OpenAIMessage, TextInput, etc.), import from shared.schemas.
"""
from enum import StrEnum
from typing import List, Optional, Union

import jsonschema
from pydantic import BaseModel, ConfigDict, Field, model_validator


class JobStatusRequest(BaseModel):
    job_id: str


class CustomFieldType(StrEnum):
    STRING = "string" # Extracted a string
    NUMBER = "number" # Extracted a float
    BOOLEAN = "boolean" # Extracted a boolean
    SELECTOR = "selector" # Extracted a string from a list of options
    OBJECT = "object" # Extracted a JSON object/dict

class CustomField(BaseModel):
    """
    Represents a custom field extracted from a transcript to store in the database
    """
    model_config = ConfigDict(populate_by_name=True)

    name: str
    description: str
    field_type: CustomFieldType
    options: Optional[List[str]] = Field(default=None, description="Options for the selector field type")
    examples: Optional[List[str]] = Field(default=None, description="Examples of the custom field in action")
    json_schema: Optional[dict] = Field(default=None, alias="schema", description="JSON schema for OBJECT field type")
    is_premium: Optional[bool] = Field(default=False, description="Whether this field uses premium extraction with a separate LLM call")
    llm_model_config: Optional[dict] = Field(default=None, description="LLM model configuration with model and reasoning_effort")
    premium_system_prompt: Optional[str] = Field(default=None, description="Override system prompt for premium field extraction")
    premium_user_message: Optional[str] = Field(default=None, description="Override user prompt for premium field extraction. Supports {{conv_history}} and {{injected_knowledge}}")
    is_message_level: Optional[bool] = Field(default=False, description="If true, this rubric is evaluated per assistant message instead of per conversation")
    is_computed: Optional[bool] = Field(default=False, description="If true, this field is computed by PCC code, not LLM extraction")

    @model_validator(mode='after')
    def validate_value_type(self):
        # Ensure examples are only set for string values
        if self.examples and self.field_type != CustomFieldType.STRING:
            raise ValueError("Examples can only be provided for string values")
        
        # Ensure options are only set for selector values
        if self.options and self.field_type != CustomFieldType.SELECTOR:
            raise ValueError("Options can only be provided for selector values")
        
        # Ensure SELECTOR type always has options
        if self.field_type == CustomFieldType.SELECTOR and not self.options:
            raise ValueError("Options must be provided for selector values")
        
        # Ensure schema is only set for object values
        if self.json_schema and self.field_type != CustomFieldType.OBJECT:
            raise ValueError("Schema can only be provided for object values")

        # Ensure OBJECT type always has schema
        if self.field_type == CustomFieldType.OBJECT and not self.json_schema:
            raise ValueError("Schema must be provided for object values")

        # Validate schema if provided for OBJECT type
        if self.field_type == CustomFieldType.OBJECT and self.json_schema:
            try:
                jsonschema.Draft202012Validator.check_schema(self.json_schema)
            except jsonschema.SchemaError as e:
                raise ValueError(f"Invalid JSON schema: {e}")
        
        return self

class CustomFieldResult(CustomField):
    """
    Represents a custom field with extracted value for the frontend to display
    """
    string_val: Optional[str] = Field(default=None, description="String value for string or selector type")
    number_val: Optional[float] = Field(default=None, description="Number value for number type")
    boolean_val: Optional[bool] = Field(default=None, description="Boolean value for boolean type")
    json_val: Optional[Union[dict, list]] = Field(default=None, description="JSON value for object type")

    @model_validator(mode='after')
    def validate_value_type(self):
        # Ensure only one value is set based on field-type
        values_set = sum(1 for val in [self.string_val, self.number_val, self.boolean_val, self.json_val] if val is not None)
        if values_set > 1:
            raise ValueError("Only one value field should be set based on field type")
        
        # Validate correct field set per type
        if (self.field_type == CustomFieldType.STRING or self.field_type == CustomFieldType.SELECTOR) and self.string_val is None and values_set > 0:
            raise ValueError("string_val must be set for STRING or SELECTOR field type")
        elif self.field_type == CustomFieldType.NUMBER and self.number_val is None and values_set > 0:
            raise ValueError("number_val must be set for NUMBER field type")
        elif self.field_type == CustomFieldType.BOOLEAN and self.boolean_val is None and values_set > 0:
            raise ValueError("boolean_val must be set for BOOLEAN field type")
        elif self.field_type == CustomFieldType.OBJECT and self.json_val is None and values_set > 0:
            raise ValueError("json_val must be set for OBJECT field type")
        
        return self
    
    def to_es_doc(self) -> dict:
        """
        Convert to Elasticsearch document format.
        """
        base = {
            "name": self.name,
            "field_type": self.field_type,  # StrEnum works as a string directly
        }
        
        if self.field_type == CustomFieldType.STRING or self.field_type == CustomFieldType.SELECTOR:
            base["string_val"] = self.string_val
        elif self.field_type == CustomFieldType.NUMBER:
            base["number_val"] = self.number_val
        elif self.field_type == CustomFieldType.BOOLEAN:
            base["boolean_val"] = self.boolean_val
        elif self.field_type == CustomFieldType.OBJECT:
            base["json_val"] = self.json_val
        
        return base

class SingleMsgCustomFieldResult(BaseModel):
    """
    A single extraction result for a message-level custom field.
    Represents one field extracted from one specific assistant message.
    """
    message_index: int = Field(description="Index of the message in the conversation")
    field_result: CustomFieldResult = Field(description="The extracted custom field result for this message")

class MsgCustomFieldResult(BaseModel):
    """
    Results for a single message-level custom field across all assistant messages.
    Contains a list of extractions (one per message) for one message-level rubric.
    """
    field_name: str = Field(description="Name of the custom field")
    results: List[SingleMsgCustomFieldResult] = Field(default=[], description="Per-message extractions for this field")
    
    def to_es_doc(self) -> dict:
        """
        Convert to Elasticsearch document format.
        Flattened structure with all value fields at the same level as message_index.
        Matches the mapping in agents/metrics/mapping/call_mapping.py
        
        Only includes the value fields, excluding all metadata
        (name, description, examples, options, schema, prompts, etc.)
        """
        return {
            "field_name": self.field_name,
            "results": [
                {
                    "message_index": extraction.message_index,
                    "field_type": extraction.field_result.field_type.value,
                    "string_val": extraction.field_result.string_val,
                    "number_val": extraction.field_result.number_val,
                    "boolean_val": extraction.field_result.boolean_val,
                    "json_val": extraction.field_result.json_val,
                }
                for extraction in self.results
            ]
        }
