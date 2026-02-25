from typing import Any, List, Optional
from pydantic import BaseModel
from logger import Backend
from custom_fields.embedding_service import get_gemini_embedding, cosine_similarity
from custom_fields.constants import CF_FEEDBACK_TOP_K, CF_FEEDBACK_SIM_THRESHOLD


class SimilarFeedback(BaseModel):
    """Model for similar feedback entries with similarity scores."""
    ticket_medium: str
    ticket_id: str
    field_value_string: Optional[str] = None
    field_value_number: Optional[float] = None
    field_value_boolean: Optional[bool] = None
    field_value_json: Optional[Any] = None
    is_correct: bool
    reason: str
    embedding: List[float]
    similarity: float
    transcript: str


def filter_feedback_by_similarity(feedbacks, transcript: str) -> List[SimilarFeedback]:
    """Filter feedback by cosine similarity to transcript.
    
    Args:
        feedbacks: QuerySet of CustomFieldFeedback objects with embeddings
        transcript: Full conversation transcript string
        
    Returns:
        List of top-k most similar feedback entries above threshold
    """
    try:
        Backend.info(f"Filtering {len(feedbacks)} feedback candidates by similarity")
        
        # Compute embedding for current transcript
        current_emb = get_gemini_embedding(transcript)
        
        # Compute cosine similarity for each feedback entry
        similarities = []
        for fb in feedbacks:
            fb_embedding = fb.embedding
            if not fb_embedding:
                continue
                
            # Use existing cosine_similarity function
            sim = cosine_similarity(current_emb, fb_embedding)
            
            if sim >= CF_FEEDBACK_SIM_THRESHOLD:
                # Create SimilarFeedback model
                fb_model = SimilarFeedback(
                    ticket_medium=fb.ticket_medium,
                    ticket_id=fb.ticket_id,
                    field_value_string=fb.field_value_string,
                    field_value_number=fb.field_value_number,
                    field_value_boolean=fb.field_value_boolean,
                    field_value_json=fb.field_value_json,
                    is_correct=fb.is_correct,
                    reason=fb.reason,
                    embedding=fb_embedding,
                    similarity=sim,
                    transcript=fb.transcript
                )
                similarities.append(fb_model)
        
        # Sort by similarity descending and return top-k
        similarities.sort(key=lambda x: x.similarity, reverse=True)
        top_k = similarities[:CF_FEEDBACK_TOP_K]
        
        Backend.info(f"Found {len(similarities)} feedbacks above threshold, returning top {len(top_k)}")
        
        return top_k
        
    except Exception as e:
        Backend.error(f"Failed to fetch and filter feedback: {e}")
        return []


def format_feedback_context(similar: List[SimilarFeedback], custom_field_name: str) -> str:
    """Format similar feedback into calibration context for LLM prompt.
    
    Uses stored transcripts from feedback entries (no Elasticsearch fetch needed).
    
    Args:
        similar: List of similar feedback entries with similarity scores
        custom_field_name: Name of the custom field being calibrated
        
    Returns:
        Formatted string to append to LLM context
    """
    if not similar:
        return ""
    
    # Format feedback with stored transcripts
    parts = [f"\n### CUSTOM FIELD CALIBRATION CONTEXT FOR: {custom_field_name} ###"]
    parts.append("Past user feedback from similar conversations:")
    
    for i, fb in enumerate(similar, 1):
        if fb.field_value_string is not None:
            val = fb.field_value_string
        elif fb.field_value_number is not None:
            val = fb.field_value_number
        elif fb.field_value_boolean is not None:
            val = fb.field_value_boolean
        elif fb.field_value_json is not None:
            val = fb.field_value_json
        else:
            val = None
        
        # Indicate whether this feedback was positive or negative
        feedback_type = "CORRECT" if fb.is_correct else "INCORRECT"
        
        # Use stored transcript from feedback entry
        transcript = fb.transcript
        
        feedback_str = (
            f"\n{i}. Similar conversation (similarity={fb.similarity:.2f}):\n"
            f"   Conversation:\n{transcript}\n\n"
            f"   System computed: {val}\n"
            f"   [{feedback_type}] User feedback: {fb.reason}"
        )
        parts.append(feedback_str)
    
    parts.append("\n### END CONTEXT ###\n")
    
    return "\n".join(parts)

