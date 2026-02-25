# Prompt to extract the potential improvement for the set of tickets 
from typing import List

from pydantic import BaseModel

from insights.insights_models import InsightItemCategory


class PotentialImprovement(BaseModel):
    title: str
    description: str
    action_items: List[str]
    category: InsightItemCategory

EXTRACT_POTENTIAL_IMPROVEMENT_PROMPT = """
You are an expert at analyzing customer support data and identifying opportunities for improvement.

OBJECTIVE (provided by the analyst):
{objective}

CONTEXT:
• You will receive, *if available*, the full agent policy for the tickets you are analysing (it will appear first under a heading `## AGENT POLICY (dominant in cluster)`).
• The policy represents the current operating rules for the AI agent that handled most tickets in this cluster.

TASK:
Analyze this cluster of customer support tickets and extract a meaningful potential improvement that would advance the stated objective.

When proposing improvements you **must**:
1. Cross-reference the policy. If the gap can be fixed by updating the policy (e.g. adding missing knowledge, allowing a new capability, changing a rule) make that explicit.
2. Ensure each action item is directly actionable (e.g. "Add X FAQ to policy", "Update rule Y to allow Z" rather than vague statements).
3. Avoid generic phrasing: be specific about the change or training needed.

INPUT FORMAT:
The data is formatted in markdown sections:
- "CURRENT CLUSTER" section contains the primary cluster you should analyze
  - Summaries explain why something happened in the ticket
  - Sample conversations show full ticket discussions
- "OTHER TOP CLUSTERS" section provides context about other issues for comparison
  - These help you differentiate the current cluster from other common issues

WHAT TO LOOK FOR IN THE DATA:
1. Recurring themes in ticket outcomes – identify patterns contributing to the current objective.
2. Knowledge gaps – situations where the AI lacked information or capability.
3. Policy limitations – where existing policies prevented resolution.
4. User intent mismatches – where the user's actual need wasn't properly addressed.
5. Procedural bottlenecks – complex processes that could be simplified.
6. Distinctive patterns – how this cluster differs from other clusters provided for context.
7. Technical vs. non-technical issues – distinguish between system limitations and process/policy issues.

OUTPUT INSTRUCTIONS:
Provide a structured JSON response with the following fields:
{{
  "title": "A concise, specific title for the improvement opportunity (5-10 words). Do NOT start with generic phrases like 'Enable AI to'. Keep it crisp and direct.",
  "description": "A clear explanation of the improvement opportunity (2-3 sentences)",
  "action_items": ["Specific action 1", "Specific action 2", "Specific action 3"],
  "category": "policy_modification | knowledge_gap | other"  
}}

Your title should be specific and actionable, not generic. 
Your description should explain the pattern you observed and why addressing it would improve resolution rates.
Focus on policy, knowledge, or process improvements that would enable AI agents to address these issues without requiring human escalation.

CATEGORY GUIDELINES (choose exactly one):
• knowledge_gap – the insight says that there is some external information needed to improve the AI's performance:
    - Ex. System prompt mentions to transfer in case of this certain issue. 
    - Ex. There are no instructions on how to handle this issue type other than to transfer.
    - When there are no meaningful instructions on how to actually resolve this issue type in the system prompt. 
• policy_modification – the insight majorly tends towards making known potential updates to the policy to improve the AI's performance.
    - Ex. The policy needs to be changed slightly without any requirement for adding new knowledge.
    - Ex. There are already instructions on how to handle this issue type, but they are not good enough to handle this issue type.
• other – everything that does not clearly fit the two definitions above.

Always provide action_items as a list of exactly 3 specific, actionable steps to implement the improvement.
Select **exactly one** category from the allowed list – choose the one that best represents the primary root-cause.
Use the context from other clusters to ensure your improvement is distinct and addresses the unique issues in the current cluster.
"""

EXTRACT_POTENTIAL_IMPROVEMENT_USER_MESSAGE = """
OBJECTIVE (provided by the analyst):
{objective}

Below is a cluster of customer support ticket summaries, along with context from other clusters.
Please analyze the CURRENT CLUSTER to identify key insights and propose a structured improvement opportunity that directly advances the stated objective.

DATA:
{ticket_summaries}

When analyzing this data:
1. Focus on the summaries within the CURRENT CLUSTER.
2. Identify recurring patterns or underlying issues related to the objective.
3. Use information from the OTHER TOP CLUSTERS section to highlight what makes this cluster distinct.
4. Pinpoint knowledge or policy gaps that, if addressed, would help achieve the objective.
5. Outline how AI agents could be empowered to resolve these issues autonomously, in line with the objective.

Based on the CURRENT CLUSTER data and the stated objective, provide a structured improvement opportunity that closes these gaps and moves closer to achieving the objective.
"""

