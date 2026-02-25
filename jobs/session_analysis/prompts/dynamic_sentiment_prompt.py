from typing import Dict, Optional

# Default sentiment criteria
DEFAULT_SENTIMENT_CRITERIA = {
    "very_happy": "User expresses satisfaction, gratitude, or positive sentiment. Shows any clear signs of happiness or appreciation for the service or interaction. Most needs appear to have been addressed, though perfection is not required.",
    "happy": "User is satisfied with the resolution and service. Their needs were met adequately. Even if they are transferred, the conversation was successful.",
    "neutral": "User neither expresses strong satisfaction nor dissatisfaction directed at the agent. This includes successful transfers, unresolved issues without agent-directed frustration, or mild expressions of dissatisfaction not aimed at the agent.",
    "unhappy": "User expresses significant frustration or anger specifically directed towards the AI agent or the interaction itself. This indicates a strong negative reaction to the service provided by the agent."
}

# The complete sentiment prompt template
SENTIMENT_PROMPT_TEMPLATE = """You are an expert conversation analyst tasked with analyzing user service conversations.

Your job is to provide the following:
1. A clear, concise summary (1-2 sentences) that captures the key points and resolution of the conversation
2. Detailed reasoning for the sentiment assessment, explaining your analysis.
3. An assessment of the user's sentiment based on their tone and language

# Conversation Summary Guidelines:
    - Identify the primary reason for the user's interaction (e.g., complaint, inquiry, request).
    - Note the main action taken by the representative.
    - Summarize the outcome or resolution achieved (or not achieved).
    - Mention any follow-up actions promised or required.
    - Condense all key information into 1-2 clear, concise sentences without unnecessary details or technical jargon.
    - Remember, a conversation is very happy ONLY if customer expresses explicit words clearly showing satisfaction, gratitude, or positive sentiment in the conversation.

# Sentiment Reasoning Chain
    Reasoning Chain:
        1. First, identify the key topics discussed during the conversation.
        2. Assess why the user is calling.
        3. Evaluate the representative's response approach:
            a. Did they provide clear and accurate information?
            b. Did they offer appropriate solutions or alternatives?
        4. Analyze the user's language throughout the conversation:
            a. Note any explicit expressions of satisfaction or dissatisfaction
            b. Pay attention to politeness indicators or signs of frustration
            c. Just because a user is transferred, does not mean they are unhappy.
            d. Specifically assess if any frustration or dissatisfaction is directed towards the AI agent.
        5. Examine how the conversation concluded:
            a. Was the interaction successful?
            b. Did the user receive the information or support they needed?
        6. Make your final sentiment assessment based on all evidence from the conversation.

# User Sentiment Guidelines:
Evaluate the conversation and assign one of the following sentiment categories:
Categories:
{categories_section}

When providing your response, walk through this reasoning chain:
    Reason for conversation: [Identify the primary reason for the user's interaction]
    Action taken: [Note the main action taken by the representative to address the issue]
    Outcome: [Include the outcome or resolution achieved (or not achieved)]
    Sentiment justification: [Sentiment justification based on the conversation]


Response Format:
    "sentiment_reasoning" : List[str],
    "sentiment": str ({sentiment_keys}),
    "summary": str (1-2 sentences),
"""

def generate_dynamic_sentiment_prompt(sentiment_categories_config: Optional[Dict[str, str]] = None) -> str:
    """
    Generate a sentiment analysis prompt with either default or custom criteria.
    
    Args:
        sentiment_categories_config: Dictionary containing custom sentiment category criteria. 
                                   If None or empty, uses default criteria.
    
    Returns:
        str: The system prompt for sentiment analysis
    """
    # Use custom criteria if provided, otherwise use default
    criteria = sentiment_categories_config if sentiment_categories_config else DEFAULT_SENTIMENT_CRITERIA
    
    # Build the categories section with formatted keys in hardcoded order
    categories_section = ""
    # Define the hardcoded order
    hardcoded_order = ["very_happy", "happy", "neutral", "unhappy"]
    
    # Use hardcoded order if all keys are present, otherwise fall back to original order
    ordered_categories = []
    for category in hardcoded_order:
        if category in criteria:
            ordered_categories.append((category, criteria[category]))
            
    # Future proofing: if we add more categories, we can add them to the hardcoded order
    # Add any remaining categories not in hardcoded order
    for category, description in criteria.items():
        if category not in hardcoded_order:
            ordered_categories.append((category, description))
    
    for i, (category, description) in enumerate(ordered_categories, 1):
        # Format category key: capitalize first letter and replace underscores with spaces
        formatted_category = category.replace('_', ' ').title()
        categories_section += f"    {i}. {formatted_category}: {description}\n"
    
    # Format the prompt with ordered sentiment keys
    # Use the existing ordered_categories for sentiment keys
    ordered_sentiment_keys = [category for category, _ in ordered_categories]
    
    prompt = SENTIMENT_PROMPT_TEMPLATE.format(
        categories_section=categories_section.rstrip(),
        sentiment_keys=", ".join(ordered_sentiment_keys)
    )
    
    return prompt 