from logging import getLogger
from typing import Optional

from agent_policies.policy_models import (
    AgentPolicyType,
    BlockNote,
    BlockNoteContradictionResponse,
    BlockNoteMarkdown,
    BlockNotePolicyContradiction,
    ContradictingFactBlockNote,
    PolicyContradiction,
)

logger = getLogger(__name__)

def find_block_note_ids_for_contradictions(policy: AgentPolicyType, contradictions: PolicyContradiction) -> BlockNotePolicyContradiction:
    """
    Find the BlockNote IDs for each contradiction in the policy.
    
    Args:
        policy: The agent policy containing all block notes
        contradictions: The contradictions returned from Gemini
        
    Returns:
        BlockNotePolicyContradiction with enhanced BlockNoteContradictionResponse objects
    """
    if not contradictions or not contradictions.contradictions:
        return BlockNotePolicyContradiction(
            contradictions=[],
            confusion_rating=contradictions.confusion_rating if contradictions else 0,
            notes=contradictions.notes if contradictions else ""
        )
        
    # Create a new BlockNotePolicyContradiction object with enhanced facts
    enhanced_contradictions = []
    
    for contradiction in contradictions.contradictions:
        enhanced_facts = []
        
        for fact in contradiction.contradicting_facts:
            # Find the scenario that contains this fact
            for scenario in policy.all_public_block_notes:
                print(f"Matching fact: {fact.scenario_name} with scenario: {scenario.name}\n\n")
                if scenario.name == fact.scenario_name:
                    print(f"FOUND SCENARIO: {scenario.name}\n\n")
                    # Search for the block note that contains the exact string
                    block_note_id = _find_block_note_with_text(
                        scenario, 
                        fact.exact_string_match
                    )
                    
                    if block_note_id:
                        # Create enhanced fact with block note ID
                        enhanced_fact = ContradictingFactBlockNote(
                            scenario_name=fact.scenario_name,
                            exact_string_match=fact.exact_string_match,
                            block_note_id=block_note_id
                        )
                        enhanced_facts.append(enhanced_fact)
                    else:
                        # If block note ID not found, create a version without ID
                        logger.warning(f"Could not find block note ID for contradiction: {fact.exact_string_match} in scenario {fact.scenario_name}")
        
        # Create enhanced contradiction response
        if enhanced_facts:
            enhanced_contradiction = BlockNoteContradictionResponse(
                contradiction=contradiction.contradiction,
                contradicting_facts=enhanced_facts
            )
            enhanced_contradictions.append(enhanced_contradiction)
        
    return BlockNotePolicyContradiction(
        contradictions=enhanced_contradictions,
        confusion_rating=contradictions.confusion_rating,
        notes=contradictions.notes
    )
    
def _find_block_note_with_text(block_note: BlockNote, text: str) -> Optional[str]:
    """
    Find the ID of the block note that contains the given text.
    
    Args:
        block_note: The BlockNote to search in
        text: The text to search for
        
    Returns:
        The ID of the block note containing the text, or None if not found
    """
    def search_blocks(blocks):
        for block in blocks:
            block: BlockNoteMarkdown = block

            # Use the new recursive helper on BlockNoteMarkdown to find the most specific match
            match_id = block.find_block_id_by_text(text)
            if match_id:
                return match_id
            
        return None
    
    return search_blocks(block_note.blocks)
