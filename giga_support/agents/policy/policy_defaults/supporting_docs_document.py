from agents.types import BlockNote, BlockNoteMarkdown, BlockNoteMarkdownType

DEFAULT_SUPPORTING_DOCS_DOCUMENT: BlockNote = BlockNote(
    name="supporting_docs_document_template",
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

        # General Information Document Guidelines
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "General Information Document Guidelines", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Define essential facts and FAQs about your business that your agent needs to understand. This helps improve agent performance beyond having this all this information inside the knowledge base.", "styles": {}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Company Information Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Company Information", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Include core facts about your business that customers frequently ask about.", "styles": {}}]
        ),
        
        #Company Information Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"[Company Name] was founded in [year] and specializes in [products/services]. Our headquarters is located in [location] with [number] locations across [regions].\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Our business hours are [days and times]. We [are/are not] open on major holidays.\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Our mission is to [mission statement]. We are committed to [core values].\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Products and Services Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Products and Services", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Include high-level information about your offerings that customers commonly inquire about.", "styles": {}}]
        ),
        
        #Products and Services Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Our [product/service category] includes [product A], [product B], and [product C]. Our most popular offering is [product name].\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"We offer [service type] at [price point/pricing structure]. Additional features include [feature A], [feature B], and [feature C].\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Our [premium offering] includes [list of premium benefits] and is available for [price/subscription term].\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Location and Facilities Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Location and Facilities", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Provide information about your physical locations and amenities.", "styles": {}}]
        ),
        
        #Location and Facilities Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Our main location is at [address]. We have [number] parking spaces available [free/paid details]. Public transportation options include [transportation details].\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Our facilities include [amenity A], [amenity B], and [amenity C]. [Specific amenity] is available [hours/days] for [free/fee details].\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"We are wheelchair accessible with [specific accessibility features]. Service animals are welcome in all areas.\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Policies and Procedures Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Policies and Procedures", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Include frequently asked policy questions that customers need quick answers to.", "styles": {}}]
        ),
        
        #Policies and Procedures Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Our [return/cancellation/rescheduling] policy allows customers to [policy details] within [timeframe]. [Additional policy conditions].\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"We accept [payment methods]. Deposits of [amount/percentage] are required for [specific services]. Payment plans are [available/not available] for purchases over [amount].\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Our [membership/loyalty] program offers [benefits]. Members receive [specific perks] and can earn [rewards details].\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Contact Information Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Contact Information", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Provide details on how customers can reach different departments or get help.", "styles": {}}]
        ),
        
        #Contact Information Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"For general inquiries, contact us at [phone number] or [email address]. Our customer service hours are [days and times].\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"For [specific department/service], please contact [department-specific contact information]. [Department name] is available [availability details].\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"For emergencies outside of business hours, please call our 24/7 support line at [emergency number].\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Common FAQ Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Common FAQs", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Include the most frequently asked questions and straightforward answers.", "styles": {}}]
        ),
        
       #Common FAQ Examples
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Q: Is [service/product] available on [specific day/time]? A: Yes, [service/product] is available [availability details].\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Q: Do you offer [specific feature/service]? A: [Yes/No], we [do/do not] offer [feature/service]. [Additional relevant details].\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Q: What is your policy on [specific topic]? A: Our policy is [concise policy explanation]. For more details, please visit [webpage/contact department].\"", "styles": {"italic": True}}]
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
            content=[{"type": "text", "text": "• Include only essential information that customers frequently ask about", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• DO NOT dump your entire knowledge base here - keep it concise and focused", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• Update regularly as information changes", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• Organize information by category to make it easy to find and update", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• Format important details (like hours, prices, or policies) consistently", "styles": {}}]
        ),
    ]
)