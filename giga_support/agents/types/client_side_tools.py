from pydantic import BaseModel
from typing import Optional

class ClientSideTool(BaseModel):
    """Client side tool call which AI agent can execute and the customer has to return the result"""
    name: str 
    input_schema: dict # json schema 
    description: str
    is_active: bool
    
    # Timeout for client side tool call - after which the LLM will be notified that the tool call has timed out
    timeout_ms: Optional[int] = None