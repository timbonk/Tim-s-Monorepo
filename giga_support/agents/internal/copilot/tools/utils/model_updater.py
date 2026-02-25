from typing import List, Optional
from agents.models import AgentPolicy


def get_update_blocks_in_model(
    agent_policy_model: AgentPolicy,
    blocks: List[dict],
    section_name: str,
    section_index: Optional[int]
) -> List[str]:
    """Update blocks in the appropriate section and return fields to save."""
    update_fields = ["diffs"]
    
    if section_index is not None:
        # List-based sections
        if section_name == "scenarios":
            agent_policy_model.scenarios[section_index]["blocks"] = blocks
            update_fields.append(section_name)
        elif section_name == "supporting_docs":
            agent_policy_model.supporting_docs[section_index]["blocks"] = blocks
            update_fields.append(section_name)
    else:
        # Single-value sections
        getattr(agent_policy_model, section_name)["blocks"] = blocks
        update_fields.append(section_name)
    
    return update_fields 