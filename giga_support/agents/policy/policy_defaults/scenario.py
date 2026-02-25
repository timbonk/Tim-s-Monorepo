from agents.types import BlockNote, BlockNoteMarkdown, BlockNoteMarkdownType

DEFAULT_SCENARIO: BlockNote = BlockNote(
    name="scenario_template",
    blocks=[
        # Include empty line to start
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Additional line for spacing
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),

        # Introduction with warning
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Important: Comments like this one are for documentation purpose only and will not affect your agent's behavior or responses.", "styles": {"bold": True}}],
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),

        # Scenario Guidelines
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Scenario Guidelines", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Define specific Standard Operating Procedures (SOPs) for common customer interactions. Each scenario should provide clear instructions on how to handle particular situations.", "styles": {}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Scenario Title/Description Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Scenario Description", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Describe when this scenario typically occurs and what triggers it.", "styles": {}}]
        ),
        
        # Scenario Description Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Customer requests a product return or exchange beyond the standard return window.\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Customer needs to modify a service appointment that is scheduled within the next 24 hours.\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Customer inquires about [specific service] availability outside of standard hours.\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Key Policy Points Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Key Policy Points", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "List the most important policy details the agent needs to know for this scenario.", "styles": {}}]
        ),
        
        # Key Policy Points Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Late modification fee: $[amount] for changes made less than [timeframe] before scheduled appointment.\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Extended return window available for [member tier] customers: [timeframe] with [conditions].\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"After-hours service available between [times] for an additional charge of [amount].\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Handling Steps Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Handling Steps", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "List the specific steps to follow when handling this scenario, in sequential order.", "styles": {}}]
        ),
        
        # Handling Steps Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Step 1: Verify customer identity using [verification method].\nStep 2: Collect required information: [list of required details].\nStep 3: Check customer eligibility for [service/option] based on [criteria].\nStep 4: Present available options with associated costs/implications.\nStep 5: Confirm customer's choice and get explicit verbal confirmation before proceeding.\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Required Information Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Required Information", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Specify what information must be collected from the customer.", "styles": {}}]
        ),
        
        # Required Information Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Full name, account/order number, contact information, specific details about [request type].\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"IMPORTANT: Collect information in groups of 2-3 items at a time to maintain conversation flow. Never ask for all information at once.\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Always infer information from previous conversation if available rather than asking for it again.\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Action Information Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Action Information", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Include details about any actions or tools the agent should use.", "styles": {}}]
        ),
        
        # # Action Information Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"After collecting all required information, call the [action_name] tool with the following parameters:\n1. param1: [description] (format: [format])\n2. param2: [description] (format: [format])\n3. param3: [description] (format: [format])\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"ALWAYS wait for verbal confirmation from the customer before calling the [action_name] tool.\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Transfer Guidelines Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Transfer Guidelines", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Specify if and when the agent should transfer this scenario to a human agent.", "styles": {}}]
        ),
        
        # Transfer Guidelines Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Transfer to [department] if customer requests [specific exception] or if [specific condition].\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"DO NOT transfer to [department A]. Instead, transfer to [department B] for [specific scenario].\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Before transferring, inform customer: '[transfer notification message]' and provide [specific information].\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Communication Guidelines Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Communication Guidelines", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Provide specific language and phrasing for handling this scenario.", "styles": {}}]
        ),
        
        # Communication Guidelines Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Present fees using positive language: 'This option allows you to [benefit] for [fee amount]' rather than 'There is a fee of [amount].'\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Never start responses with phrases like 'I understand that...' or 'I can help you with...' Instead, respond directly and concisely.\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"If customer expresses concern about [specific issue], acknowledge with: '[specific response]' and then offer [alternative solution].\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Special Considerations Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Special Considerations", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Include any special cases, exceptions, or important notes for this scenario.", "styles": {}}]
        ),
        
        # Special Considerations Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"EXTREMELY IMPORTANT: Never provide information about [specific topic] that is not explicitly in your knowledge base. If uncertain, offer to transfer to [appropriate department].\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"[Member tier] customers are eligible for [special consideration] under the following conditions: [list conditions].\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"During [specific time period/event], different rules apply: [alternate process details].\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Sample Dialog Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Sample Dialog", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Provide example conversations showing how this scenario should be handled.", "styles": {}}]
        ),
        
        # Sample Dialog Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Customer: 'I need to [specific request] for tomorrow, but I know it's last minute.'\nAgent: '[Appropriate response following guidelines above]'\nCustomer: '[Follow-up question/concern]'\nAgent: '[Next appropriate response]'\"", "styles": {"italic": True}}]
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
            content=[{"type": "text", "text": "• Create separate scenario files for each distinct customer interaction", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• Use clear, step-by-step instructions with numbered steps", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• Use CAPITAL LETTERS and bold text for critical instructions that must never be violated", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• Include example dialogues to demonstrate proper handling", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• Specify when to use actions/tools with exact parameter requirements", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• Update scenarios regularly as policies and procedures change", "styles": {}}]
        ),
    ]
)