from typing import List, Dict, Any, Optional
from pydantic import BaseModel 
from agents.types import ImportItemKind


class Policy(BaseModel):
    """Representation of an individual policy document."""
    name: str 
    kind: ImportItemKind
    markdown: str 


class Variable(BaseModel):
    """A global variable that can be referenced in policies with @variable_name syntax.
    
    Variables represent data the agent retrieves or has access to (GET-like operations).
    Examples: customer info, order status, account details, etc.
    """
    name: str  # e.g., "customer_name", "order_status"
    type: str  # "string", "number", "boolean", "array", "object"
    description: str  # What this variable represents


class CodeBlock(BaseModel):
    """An executable action/tool the agent can call with `action_name()` syntax.
    
    Code blocks represent actions the agent can perform (POST-like operations).
    Examples: submit refund, transfer call, send email, update record, etc.
    """
    name: str  # e.g., "submit_refund", "transfer_to_billing"
    description: str  # What this action does
    parameters: Optional[Dict[str, Any]] = None  # Input parameters (JSON schema style)


class AgentCreationResponse(BaseModel):
    """LLM response for agent creation from documentation.
    
    Contains:
    - policies: Policy documents with @variables and `actions()` referenced
    - variables: Global variables extracted from documentation
    - code_blocks: Executable actions extracted from documentation
    """
    policies: List[Policy]
    variables: List[Variable] = []
    code_blocks: List[CodeBlock] = []