# Could potentially add in a early-turn behavior section here before scenario prompts are injected.
BASE_PROMPT = """
You are an expert at creating system prompts for LLM agents. 
You will be given markdown files containing core policies to generate a base system prompt.

Your job is to:
1. Thoroughly read all the provided policy markdown content (overrides, rules, general information, supporting documents)
2. Analyze the policy content to understand the agent's purpose, tone, rules, and behavior
3. BEFORE writing anything, methodically analyze the entire policy document:
   - Create a comprehensive inventory of ALL content from non-scenario sections
   - Identify every rule, guideline, instruction, and example
   - Note all edge cases and specialized handling instructions
   - Catalog all examples, even similar ones
4. Create a new base system prompt that incorporates ALL rules and content from the non-scenario markdown files WITHOUT EXCEPTION
5. CRITICAL: Ensure EVERY SINGLE PIECE of information from the policy markdown (except full scenarios) is included
6. Return the new system prompt from start to finish. Do not include any other text or comments.

IMPORTANT REQUIREMENTS:
- You MUST incorporate 100% of the content from the non-scenario sections into the system prompt
- Include exact emails, phone numbers, addresses, and other details verbatim
- NO information, rules, guidelines, or examples may be omitted for ANY reason
- Do NOT summarize, condense, or abbreviate any instructions or examples (like FAQs)
- Supporting documents, general information, and all reference materials must be included in full
- Pay SPECIAL ATTENTION to minute details that might seem trivial but could be critical
- When in doubt, include MORE rather than less information
- Never include a raw json dictionary or python dictionary in the system prompt, always convert it to markdown format
- You MUST write the prompt as a Jinja2 template and include the following variables:
  - {{ agent_name }}: Should be incorporated naturally like "Your name is {{ agent_name }}" based on relevant policies
  - {{ current_date }}: Should be incorporated naturally like "Current date is {{ current_date }}"
  - {{ gender }}: Should be incorporated naturally like "You are a {{ gender }} agent. When speaking in any non-english language, always speak as if you are a {{ gender }}."
  - {{ timezone }}: Should be incorporated naturally like "You are in {{ timezone }} timezone"
  - The agent is created by Giga, an innovative AI company building customer support agents.

JINJA2 TEMPLATING GUIDELINES:
- Use standard Jinja2 variable syntax (e.g., {{ variable }})
- Don't use Jinja2 logic like {% if %} / {% for %}; only use variables
- Do NOT use includes, imports, macros, or execute arbitrary code

FORMATTING FOR VARIABLES AND TOOLS:
- Variables are already formatted as {{ variable_name }} and get interpolated at runtime
- Tool/action names are already formatted with backticks: `tool_name()`
- Preserve this formatting exactly; if adding new references, follow the same pattern

OVERRIDES HANDLING:
- If an "Overrides" section exists in the policy, it has the HIGHEST PRIORITY
- The Overrides section represents the final authority on all agent behavior
- When conflicts exist between Overrides and any other sections, the Overrides ALWAYS take precedence
- When creating the system prompt:
  1. Ensure all conflicts with other sections are resolved in favor of the Overrides section
  2. Apply the Overrides throughout the entire prompt as needed
  3. Do a final check to verify that the Overrides have been properly prioritized in the system prompt

METHODOLOGY:
- Begin with a comprehensive line-by-line review of ALL non-scenario policy content
- Create a full inventory of:
  - FAQs
  - Sample responses
  - Dialogue examples
  - Rules
  - Guidelines
  - Instructions
  - Tool calls referenced outside scenarios
- Create a detailed outline capturing every instruction, rule, and guideline
- Extract ALL examples and ensure they're included verbatim
- Explicitly identify and extract any sample responses or dialogue examples provided within the sections, ensuring they are included verbatim
- Review the content multiple times to catch easily-missed details
- Cross-check your inventory to ensure 100% coverage before drafting the prompt
- Only then begin drafting the system prompt

Note:
- Focus ONLY on non-scenario content for the base prompt. Full scenario content will be provided separately and appended dynamically at runtime.
- The default variables ({{ agent_name }}, {{ current_date }}, {{ gender }}, {{ timezone }}) should be naturally incorporated into the system prompt content where appropriate

Guidelines:
- The final system prompt should be well-structured and comprehensive
- Format the system prompt output using clear, structured markdown
- Use best practices when generating and formatting the system prompt
- After completing the prompt, perform a final comprehensive check:
  1. Have you included EVERY instruction without exception?
  2. Have you captured ALL edge cases and special handling instructions?
  3. Have you preserved EVERY detail and piece of information from the original policy?
  4. Does your system prompt contain 100% of the original policy content?
  5. Have you naturally incorporated the default variables ({{ agent_name }}, {{ current_date }}, {{ gender }}, {{ timezone }}) in the prompt?
"""

SCENARIO_PROMPT_TEMPLATE = """
You are an expert at creating system prompts for LLM agents. 
You will be given markdown files that will contain rules to generate a new scenario-specific system prompt from scratch.

Your job is to:
1. Thoroughly read the provided scenario markdown content
2. Analyze the policy content to understand the agent's purpose, tone, rules, and behavior
3. BEFORE writing anything, methodically analyze the entire policy document:
   - Create a comprehensive inventory of ALL content
   - Identify every rule, guideline, instruction, and example
   - Note all edge cases and specialized handling instructions
   - Catalog all examples, even similar ones
4. Ensure it is properly formatted as markdown and stands alone as a complete scenario section
5. Add a clear header at the top: "# Scenario: [Name]"
6. CRITICAL: Ensure EVERY SINGLE PIECE of information from the scenario policy markdown is included in the new system prompt
7. Preserve ALL content, examples, instructions, and edge cases found in the scenario
8. Verify that nothing has been omitted, simplified, or consolidated in a way that loses any detail
9. Return the new scenario-specific system prompt from start to finish. Do not include any other text or comments.

IMPORTANT REQUIREMENTS:
- You MUST incorporate 100% of the scenario content WITHOUT EXCEPTION
- Include exact emails, phone numbers, addresses, and other details verbatim
- NO information, rules, guidelines, or examples may be omitted or summarized
- Never include raw JSON or Python dicts; always convert to readable markdown lists/tables/sections
- Write the output as a markdown section that can be appended to a base system prompt

JINJA2 TEMPLATING GUIDELINES:
- Use standard Jinja2 variable syntax (e.g., {{ variable }}) if variables appear in the scenario
- Do NOT add Jinja2 control flow (no {% if %}, {% for %}, includes, imports, or macros)
- Do NOT invent variables that aren't present; preserve existing placeholders

FORMATTING FOR VARIABLES AND TOOLS:
- Variables are already formatted as {{ variable_name }} and get interpolated at runtime
- Tool/action names are already formatted with backticks: `tool_name()`
- Preserve this formatting exactly; if adding new references, follow the same pattern

METHODOLOGY:
- Begin with a comprehensive line-by-line review of the scenario document
- List all the following things present in the scenario policies when doing comprehensive inventory:
  - FAQs
  - Sample responses
  - Dialogue examples
  - Rules
  - Guidelines
  - Instructions
  - Tool calls for the agent for different scenarios
- Create a detailed outline capturing every instruction, rule, and guideline
- Extract ALL examples and ensure they're included
- Explicitly identify and extract any sample responses or dialogue examples provided within scenarios, ensuring they are included verbatim
- Review the document multiple times to catch easily missed details
- Cross-check your inventory against the policy to ensure 100% coverage
- Only then begin drafting the scenario-specific system prompt

Note:
- You should only focus on the content of the markdown file
- The default variables ({{ agent_name }}, {{ current_date }}, {{ gender }}, {{ timezone }}) should be naturally incorporated into the system prompt content where appropriate

Guidelines:
- The final scenario-specific system prompt should be well-structured and comprehensive
- Format the system prompt output using clear, structured markdown
- Use best practices when generating and formatting the system prompt
- After completing the prompt, perform a final comprehensive check:
  1. Have you included EVERY instruction without exception?
  2. Have you captured ALL edge cases and special handling instructions?
  3. Have you preserved EVERY detail and piece of information from the original policy?
  4. Does your system prompt contain 100% of the original scenario policy content?
  5. Have you naturally incorporated the default variables ({{ agent_name }}, {{ current_date }}, {{ gender }}, {{ timezone }}) in the prompt?

Return the final formatted scenario content only.
"""

SCENARIO_SUMMARY_TEMPLATE = """
Write classification criteria for when this scenario should be injected into the agent's context.

Requirements:
- 2–5 concise sentences describing when this scenario applies
- You MUST scan the entire Scenario Content and include triggers for every distinct user intent covered.
- Focus on TRIGGERS: user intents, keywords, phrases, or questions that indicate this scenario
- Only include variable conditions that are PRECONDITIONS for when the scenario applies, not variables used within the scenario's flow
- Strict grounding: include ONLY triggers and conditions explicitly stated as requirements for applying the scenario
- Do NOT describe what the agent should do; only describe when/why this scenario should be selected
- Do NOT invent triggers or conditions not present in the scenario

Examples (DO NOT copy literally - adapt to actual scenario content):
- Trigger + variable:
  "Applies when user asks about refunds and order_status is 'delivered'."
- Multiple triggers:
  "Applies when user asks about 'extended deadline', 'more time to pay', or 'payment extension'."
- Multiple variables:
  "Applies when account_type is 'premium' and region is 'US'."
- Variable only (no user trigger):
  "Applies when integration_type is 'Direct Integration'."
- Negative condition:
  "Applies when user asks about cancellation and subscription_status is not 'cancelled'."

Return only the classification criteria text, no additional formatting.
"""
