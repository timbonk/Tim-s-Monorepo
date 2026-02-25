from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from services.types import PaginationInfo

class AgentTemplate(BaseModel):
    """
    Pydantic model representing a serialized AgentTemplate
    """
    id: str
    name: str
    description: Optional[str] = ""
    agent_type: str
    org_id: str
    user_id: str
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    team_id: Optional[str] = None
    
class GetAllAgentTemplatesResponse(BaseModel):
    """
    Model for getting a paginated list of agent templates
    """
    agent_templates: List[AgentTemplate]
    pagination: PaginationInfo
    error: Optional[str] = None

class AgentFilter(BaseModel):
    """
    Filters used to get agents from database
    """
    keywords: Optional[List[str]] = []
    page: int = 1
    items_per_page: int = 10
    sort_by: str = 'updated_at'
    sort_order: str = 'desc'
    team_id: Optional[str] = None