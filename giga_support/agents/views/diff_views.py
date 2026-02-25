import json
from typing import List
from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes
from pydantic import BaseModel
from auth.utils import auth, get_user_org_info
from logger import Backend
from agents.types.diff_types import DiffSection
import litellm
from agents.prompts.commit_message import SYSTEM_PROMPT

class GenerateCommitMessageRequest(BaseModel):
    """Request model for generating commit message"""
    agent_name: str
    diffs: List[DiffSection]


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def generate_commit_message(request):
    """
    Generate a commit message based on agent diffs from frontend.
    
    Expected request body:
    {
        "agent_name": "Customer Support Agent",
        "diffs": [
            {
                "title": "System Prompt",
                "description": "Main system prompt",
                "folder": "agent",
                "file": "system_prompt.md",
                "section": "",
                "original": "old content...",
                "modified": "new content...",
                "devOnly": false
            },
            ...
        ]
    }
    """
    try:
        # Validate user
        user_info = get_user_org_info(request.propelauth_user)
        if user_info.get('error'):
            return JsonResponse({"error": "User not found"}, status=400)
        
        # Parse and validate request
        data = json.loads(request.body)
        validated_data = GenerateCommitMessageRequest(**data)
        
        # Generate commit message based on diffs
        commit_message = _generate_commit_message_from_diffs(
            agent_name=validated_data.agent_name,
            diffs=validated_data.diffs
        )
        
        return JsonResponse({
            "commit_message": commit_message
        }, status=200)
        
    except json.JSONDecodeError:
        Backend.error("Invalid JSON in request body")
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    except Exception as e:
        Backend.error(f"Error generating commit message: {str(e)}")
        return JsonResponse({"error": str(e)}, status=500)


def _generate_commit_message_from_diffs(agent_name: str, diffs: List[DiffSection]) -> str:
    """Generate a concise commit message using GPT-4.1-mini via LiteLLM.

    Falls back to the old heuristic if the LLM call fails for any reason.
    """

    # Filter out dev-only diffs first
    filtered_diffs = [diff for diff in diffs if not diff.devOnly]

    if not filtered_diffs:
        return f"No changes to {agent_name}"

    user_content = json.dumps({
        "agent_name": agent_name,
        "diffs": [diff.model_dump(mode="json") for diff in filtered_diffs],
    })

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]

    try:
        response = litellm.completion(model="gpt-4.1-mini", messages=messages, temperature=0.0)  # type: ignore
        return response["choices"][0]["message"]["content"].strip()  # type: ignore[index]
    except Exception as e:
        # If LLM fails, fall back to heuristic summary of first diff title
        Backend.error(f"LLM commit message generation failed: {str(e)}")
        primary_title = filtered_diffs[0].title
        return f"{agent_name}: updated {primary_title.lower()}"