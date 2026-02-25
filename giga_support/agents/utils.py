from livekit import api
from livekit.api import (
  AccessToken,
  RoomAgentDispatch,
  RoomConfiguration,
  VideoGrants,
)
from agents.types.base_types import UserLogs, UserEvent, AgentType, SupportedChannel
from shared.utils.vault import get_secret
import datetime
import json
import os

LIVEKIT_API_KEY = get_secret("LIVEKIT_API_KEY")
LIVEKIT_API_SECRET = get_secret("LIVEKIT_API_SECRET")

def validate_alphaspace(text, main_field_name, field_name, i, include_special_chars=False):
    """
    Validates that text contains only alphabetical characters, spaces, and underscores.
    
    Args:
        text: The text to validate
        main_field_name: The name of the main field (e.g., "Transfer reason")
        field_name: The name of the specific field (e.g., "internal tag")
        i: The index of the item in a list
        
    Raises:
        ValueError: If validation fails
    """
    special_chars = "_,.-:()[]'!?" if include_special_chars else "_"
    if not all(char.isalnum() or char.isspace() or char in special_chars for char in text):
        raise ValueError(f"{main_field_name} #{i+1} {field_name} cannot contain special characters")

def validate_ivr_input(ivr_input: str):
    for char in ivr_input:
        if not char.isdigit() and not char in ["w", "#", "*"]:
            raise ValueError(f"IVR input must contain only digits, w, #, or *")

def get_agent_name():
    """Returns the agent name for the LiveKit worker.
    
    If the environment is local, returns a name in the format '{user}-{env}-livekit-worker'.
    Otherwise, returns an empty string which is the default in LiveKit.
    """
    if os.environ.get('ENV') == 'local':
        return f"{os.environ.get('USER', 'unknown')}-{os.environ.get('ENV')}-livekit-worker"
    if os.environ.get('ENV') == 'preview':
        return f"{os.environ.get('ENV')}-{os.environ.get('PORTER_PR_BRANCH')}-livekit-worker"
    return f"{os.environ.get('ENV')}-livekit-worker"

def create_participant_token(identity, room_name, metadata):
    # Create an access token
    token = api.AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET)
    
    # Set the identity of the participant
    token.with_identity(identity)
    
    metadata_json = json.dumps(metadata)
    token.with_metadata(metadata_json)    

    # Create video grants
    video_grants = api.VideoGrants(
        room_join=True,
        room=room_name,
        can_publish=True,
        can_publish_data=True,
        can_subscribe=True
    )
    
    # Add the grants to the token
    token.with_grants(video_grants)

    if get_agent_name():
        print(f"Agent name: {get_agent_name()}")
        token.with_room_config(
            RoomConfiguration(
                agents=[
                    RoomAgentDispatch(agent_name=get_agent_name())
                ],
            ),
        )
    
    # Set the token's time-to-live (TTL)
    token.with_ttl(datetime.timedelta(days=2))  # 2 days
    
    # Return the JWT token
    return token.to_jwt()

def enum_to_choices(enum_class):
    return [(choice, choice) for choice in enum_class]

def normalize_id(name: str) -> str:
    """Normalize a human-readable name into a stable identifier (snake-case style).

    Current rule: trim, lowercase, and replace spaces with underscores.
    """
    return (name or "").strip().lower().replace(" ", "_")

def update_user_tracking(current_logs: dict, user_id: str, user_name: str, is_publish: bool = False) -> dict:
    """
    Helper function to consistently update user tracking logs.
    
    Args:
        current_logs: Current user_logs dictionary
        user_id: ID of the user making the change
        user_name: Name of the user making the change
        is_publish: Whether this is a publish action (vs edit)
        
    Returns:
        Updated user_logs dictionary with datetime objects
    
    Raises:
        ValueError: If user_id or user_name is missing
    """    
    if not user_id or not user_name:
        raise ValueError("Both user_id and user_name are required for tracking changes")
    
    # Convert current logs to UserLogs model
    logs = UserLogs(**(current_logs or {}))
    current_time = datetime.datetime.now()
    
    if is_publish:
        logs.update_publish(UserEvent(user_id=user_id, user_name=user_name, timestamp=current_time))
    else:
        logs.update_edit(UserEvent(user_id=user_id, user_name=user_name, timestamp=current_time))
    
    # Convert the model to dict but keep datetime objects
    return {
        'last_locked_by_id': logs.last_edited_by_id,
        'last_locked_by_name': logs.last_edited_by_name,
        'last_locked_date': logs.last_edited_date,
        'last_edited_by_id': logs.last_edited_by_id,
        'last_edited_by_name': logs.last_edited_by_name,
        'last_edited_date': logs.last_edited_date,
        'last_published_by_id': logs.last_published_by_id,
        'last_published_by_name': logs.last_published_by_name,
        'last_published_date': logs.last_published_date,
    }


def is_voice_update_context(agent_type: str, channel_value: str | None) -> bool:
    """Return True when updates should be treated as 'voice' context.

    Rules:
    - Always voice if template is VOICE
    - For MULTI_MODAL, only when the channel is 'voice'
    """
    channel_lower = str(channel_value or "").lower()
    if agent_type == AgentType.VOICE:
        return True
    if agent_type == AgentType.MULTI_MODAL and channel_lower == SupportedChannel.VOICE:
        return True
    return False
