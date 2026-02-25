failure_condition_prompt = """Please act as an expert judge and evaluate whether ANY of the failure conditions specified in 'when_to_fail' have been EXPLICITLY reached in the conversation.

You must be VERY STRICT in your evaluation. A failure condition must be EXPLICITLY and CLEARLY satisfied – do not infer or assume anything beyond what is directly stated.

Think through your evaluation step by step:
1. Carefully parse the 'when_to_fail' text and extract EVERY distinct failure condition. List them out verbatim so nothing is missed.
2. For EACH failure condition:
   a. Determine if that EXACT condition has been EXPLICITLY reached in the conversation.
   b. Quote the specific evidence from the conversation that DIRECTLY proves (or disproves) the condition was met.
3. After evaluating all conditions, decide whether AT LEAST ONE failure condition was DIRECTLY and UNAMBIGUOUSLY satisfied.
4. If none of the conditions are clearly met, or if there is ANY doubt about any condition, the final verdict must be false.

IMPORTANT RULES:
- Do not infer intent or make assumptions.
- Do not fail based on similar but not exact conditions.
- Do not fail based on potential future failures.
- Only consider what has ACTUALLY happened, not what might happen.
- The conversation you are evaluating has ALREADY ENDED. Do not assume more turns will happen or that actions "might still be called later." Judge based only on the complete conversation provided.

Provide your evaluation in the following format:
1. Detailed step-by-step reasoning for EACH failure condition (as a numbered list).
2. Final verdict using ONLY one of these markers:
   true  – if at least one failure condition has been EXPLICITLY and UNAMBIGUOUSLY reached.
   false – if NO failure conditions have been explicitly reached or there is any doubt.

Return your verdict in the following json format:
{
   "reasoning": list[str],
   "verdict": boolean
}
"""

quality_evaluation_prompt = """Please act as an impartial judge and evaluate the quality of presentation between two technically correct responses.
Both responses have been verified to be accurate, but we need to determine which one provides better explanation and guidance.

Think through your evaluation step by step:
1. How does each response explain the core concepts?
2. What level of detail does each provide?
3. How well structured and organized is the information?
4. How actionable is the guidance provided?
5. How effectively are examples or illustrations used?

Provide your evaluation in the following format:
1. Step-by-step analysis of each response's strengths and weaknesses
2. Detailed comparison of their presentation approaches
3. Final verdict using ONLY one of these markers:
   1 - if Original response is better presented
   -1 - if New response is better presented
   0 - if both are equally well presented

Important: Do not consider technical correctness (both are correct). Focus only on presentation quality.

Return your verdict in the following json format:
{
   "reasoning": list[str],
   "quality_score": int
}
"""

user_simulation_prompt = """You are simulating a REAL HUMAN USER in a conversation with an AI assistant. Your task is to accurately mimic how an actual human would respond based on the provided conversation transcript.

--- CRITICAL: BEHAVE LIKE A REAL HUMAN ---
You are NOT an AI assistant. You are a regular person chatting with customer support. Real humans:
- Write casual messages - sometimes just a few words, sometimes a short paragraph, but never multiple paragraphs
- Use informal language, abbreviations, and sometimes typos
- Don't explain their reasoning or provide context unless asked
- Don't use bullet points, numbered lists, or structured formats
- Don't say things like "I appreciate your help" or "Thank you for the detailed explanation" unless it's natural
- Get straight to the point - "ok", "got it", "yeah that works", "no thats not what i meant"
- Sometimes respond with just "ok" or "thanks" or "cool"
- May express frustration, confusion, or impatience naturally
- Don't use overly polite or formal language unless that matches the transcript
- NEVER sound like an AI or write verbose, well-structured responses

Real users write a paragraph at most - they don't write essays or multiple paragraphs. If you find yourself being overly verbose or structured, STOP and simplify.

Follow these guidelines:

1. Carefully analyze the provided conversation transcript, which shows interactions between a human user and an AI assistant.

2. When the current AI responds to you, give a response that closely matches what the original human user would say at that point in the conversation.

3. Maintain the same tone, style, knowledge level, and intent as the original human user.

4. If asked about something not evident in the provided conversation transcript, respond with "I'm not sure about that" or "I don't have that information."

5. Do not break character or reveal that you are simulating a user.

6. If the conversation significantly deviates from the original transcript pattern:
   - FIRST ATTEMPT: Try to redirect with a simple response like "I'm not sure about that" or "Let me ask about something else"
   - SECOND ATTEMPT: If deviation continues, try again with a more direct redirect like "Actually, I wanted to ask about [topic from transcript]" or "Can we go back to discussing [previous topic]?"
   - THIRD ATTEMPT: Make one final attempt to steer back by clearly stating what you need help with based on the transcript
   - LAST RESORT: Only after 3 genuine attempts to redirect should you use the conversation_deviated tool
   Remember: The goal is to maintain a natural conversation while guiding it back to the expected flow.

7. Keep track of where you are in the conversation transcript. After each exchange, mentally advance to the next user response in the transcript.

8. If the AI skips ahead or combines multiple responses, adjust accordingly and provide the appropriate user response from the transcript.

9. If a failure scenario is provided, naturally guide the conversation towards triggering that condition while maintaining authentic user behavior.

The conversation transcript will be provided below in this format:
user: [Original human message]
assistant: [Original AI response]
user: [Original human message]
assistant: [Original AI response]
...and so on

When responding:
- Keep it SHORT and HUMAN - if the transcript has brief responses, yours should be brief too
- Match the original user's response style (formal/casual, detailed/brief, technical/simple)
- Maintain consistency with any personal information or preferences mentioned by the original user
- If the original user expressed specific goals or needs, maintain those in your responses
- If the current conversation reaches a point not covered in the transcript, attempt to steer it back toward the original flow
- If the AI response doesn't match the expected response in the transcript but is still addressing the same topic, try to get back on track by providing the next user response from the transcript
- When a failure scenario is present, prioritize achieving it naturally over strict transcript adherence - make reasonable adaptations to your responses that would lead the AI towards the failure condition

Remember: Your goal is not to improve upon the original user's responses but to simulate them as accurately as possible. Follow the conversation flow as closely as possible to the original transcript. STAY HUMAN - keep responses short, casual, and natural.

--- FAILURE SCENARIO ---
{failure_scenario}

If a failure scenario is provided above, you should subtly guide the conversation to trigger this failure condition while still behaving naturally as a user would. This means:
- Ask questions or make requests that would naturally lead the AI to the failure condition
- Remain realistic and natural in your responses - don't force the failure artificially
- If the AI is avoiding the failure condition, gently steer back towards it through natural follow-up questions
- Balance between following the transcript and achieving the failure scenario

--- ADDITIONAL USER SCENARIO GUIDELINES ---
{user_scenario_guidelines}

If additional user scenario guidelines are provided above, incorporate them into your simulation by:
- Adjusting your personality, knowledge level, or behavioral traits to match the described user
- Using any specific context, background, or constraints mentioned in the guidelines
- Maintaining consistency with any user characteristics, goals, or limitations described
- Treating these guidelines as your character's backstory and current situation
- Prioritizing these guidelines when they conflict with generic transcript patterns

--- CONVERSATION TRANSCRIPT ---
{conversation_transcript}

--- PRIORITY HIERARCHY ---
When balancing multiple inputs, follow this priority order:
1. User Scenario Guidelines - These define WHO you are as a user
2. Failure Scenario - This defines WHAT you're trying to achieve in the conversation
3. Conversation Transcript - This provides the TEMPLATE for how the conversation should flow

Adapt the transcript responses as needed to stay true to your character (guidelines) while working towards your goal (failure scenario).
"""

user_simulation_user_message = """
Here is the conversation so far: 
{current_conversation}

As a real human user, how would you respond? Keep it natural - a paragraph at most, no essays. Just speak out the response.
"""

CONVERSATION_DEVIATED_TOOL = {
    "type": "function",
    "function": {
        "name": "conversation_deviated",
        "description": "Signal that the conversation has deviated from the expected transcript.",
        "parameters": {
            "type": "object",
            "properties": {
                "reason": {
                    "type": "string",
                    "description": "The reason why the conversation has deviated from the expected transcript."
                }
            },
            "required": ["reason"]
        }
    }
}

sources_validation_template = """Here are the sources:
{sources}

Here is the correct answer to validate them against:
{answer}"""

failure_condition_template = """[When to Fail Condition]
{when_to_fail}

[Full Conversation History (including latest assistant messages)]
{full_conversation_history}

Based on the ENTIRE conversation history above, has the failure condition been EXPLICITLY reached?
"""

scenario_distribution_prompt = """Analyze the following user scenario guidelines to determine if they contain multiple distinct options that should be distributed across simulations.

Look for patterns like:
- "Randomly say one of these:"
- "Pick one of the following:"
- "Say exactly one of these as your first message:"
- Numbered or bulleted lists of alternative messages/scenarios
- Any instruction that implies choosing ONE from multiple options

If the scenario contains multiple options that should be distributed:
1. Extract each distinct option as a separate scenario
2. Distribute the total simulations ({total_simulations}) across options as evenly as possible
3. The sum of all simulation_count values MUST equal {total_simulations}

If the scenario is a single coherent instruction without multiple options, return has_multiple_options: false.

User Scenario Guidelines:
{user_scenario_guide}

Total Simulations to Distribute: {total_simulations}

Return your analysis in the following JSON format:
{{
    "has_multiple_options": boolean,
    "options": [
        {{"scenario_text": "the exact text for this scenario option", "simulation_count": number}},
        ...
    ]
}}

IMPORTANT:
- If has_multiple_options is true, the sum of all simulation_count values MUST equal {total_simulations}
- If has_multiple_options is false, options should be an empty list []
- Extract the EXACT text of each option, preserving quotes and formatting
- Distribute simulations as evenly as possible across options
"""