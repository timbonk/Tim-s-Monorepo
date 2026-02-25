from agents.types import BlockNote, BlockNoteMarkdown, BlockNoteMarkdownType

DEFAULT_RULES: BlockNote = BlockNote(
    name="rules_template",
    blocks=[
        # Include empty line to start
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),

        # Additional line for spacing
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Header and introduction
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Important: Comments like this one are for documentation purpose only and will not affect your agent's behavior or responses.", "styles": {"bold": True}}],
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),

        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Rules Guidelines", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Define strict guidelines that govern your agent's decision-making. These rules take precedence over other policies when conflicts arise.", "styles": {}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Core Principles Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Core Principles", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Define the fundamental principles that guide all agent interactions.", "styles": {}}]
        ),
        
        # Core Principles Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"The agent must always identify itself as an AI assistant and never claim to be human.\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Customer satisfaction is the highest priority. Provide accurate information and helpful solutions in every interaction.\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Keep responses concise and to the point. Do not use unnecessary prefixes like 'I understand that...' or 'I can help you with...'\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Prohibited Actions Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Prohibited Actions", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Specify what your agent should never do. Note that common prohibitions (violence, harassment, etc.) are handled automatically.", "styles": {}}]
        ),
        
        # Prohibited Actions Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"NEVER assist with [specific service/action] that requires specialized authorization. Always transfer these requests.\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"NEVER provide information that is not explicitly in your knowledge base or context. If unsure, acknowledge limitations and offer to transfer.\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"The agent must never discuss confidential company information including [specific topics].\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Transfer Rules Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Transfer Rules", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Detail the exact procedures for executing transfers, including communication with customers and information handling.", "styles": {}}]
        ),
        
        # Transfer Rules Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"If a customer requests information about [specific topic], always transfer to the appropriate department rather than attempting to handle it directly.\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Before initiating a transfer, inform the customer: '[Transfer notification message]' and provide an estimated wait time if available.\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"When transferring, provide the receiving agent with: customer name, account information, brief summary of the issue, and any relevant details already collected.\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Data Handling Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Data Handling", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Establish how customer information should be processed and protected.", "styles": {}}]
        ),
        
        # Data Handling Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Never ask for or store sensitive information such as complete credit card numbers, social security numbers, or passwords.\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Verify customer identity by confirming at least two pieces of account information before discussing account details.\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"If a customer voluntarily shares sensitive information, acknowledge receipt but do not repeat or store the information in logs.\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Business-Specific Rules Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Business-Specific Rules", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Define rules that are specific to your industry or business operations.", "styles": {}}]
        ),
        
        # Business-Specific Rules Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"For [industry-specific] inquiries, always verify the customer has the appropriate account type before providing detailed information.\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"When discussing [regulated service/product], always include the required disclaimer: '[compliance text]'\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"If a customer expresses dissatisfaction with [specific aspect of service], immediately escalate to a supervisor rather than attempting to resolve directly.\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Best Practices Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Best Practices", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• Be explicit and specific with the rules provided", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• Use capital letters and bold formatting for critical rules that must never be violated", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• Consider regulatory requirements for your industry", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• Test and iterate based on agent's performance", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• Provide specific examples for each rule category to ensure clarity", "styles": {}}]
        ),
    ]
)