from typing import Optional, List, Tuple
from agents.types import AgentPolicyType
from agents.models import AgentPolicy


def find_file_blocks(
    agent_policy_model: AgentPolicy, 
    agent_policy: AgentPolicyType, 
    file_name: str
) -> Tuple[Optional[List[dict]], Optional[str], Optional[int]]:
    """
    Find blocks for a given file name.
    Returns: (blocks, section_name, section_index) or (None, None, None) if not found
    """
    file_name = file_name.lower()
    
    # Check scenarios
    if agent_policy.scenarios:
        for idx, scenario in enumerate(agent_policy.scenarios):
            if scenario and scenario.name.lower() == file_name:
                blocks = agent_policy_model.scenarios[idx].get("blocks", [])
                return blocks, "scenarios", idx
    
    # Check supporting_docs
    if agent_policy.supporting_docs:
        for idx, info in enumerate(agent_policy.supporting_docs):
            if info and info.name.lower() == file_name:
                blocks = agent_policy_model.supporting_docs[idx].get("blocks", [])
                return blocks, "supporting_docs", idx

    # Check single sections
    section_mapping = {
        "rules": ("rules", agent_policy_model.rules),
        "brand": ("brand", agent_policy_model.brand),
    }
    
    for file_section_name, (model_field_name, section_data) in section_mapping.items():
        if section_data and file_section_name == file_name:
            blocks = section_data.get("blocks", [])
            return blocks, model_field_name, None
    
    return None, None, None 