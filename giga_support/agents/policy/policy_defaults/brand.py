from agents.types import BlockNote, BlockNoteMarkdown, BlockNoteMarkdownType

DEFAULT_BRAND: BlockNote = BlockNote(
    name="brand_template",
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
            content=[{"type": "text", "text": "Messaging Guidelines", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Define how your agent communicates with customers across different scenarios. These templates help establish a consistent brand voice and response style.", "styles": {}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Brand Voice Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Brand Voice", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Your brand voice represents your company's personality and values in all customer interactions.", "styles": {}}]
        ),
        
        # Brand Voice Options Subsection
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Voice Options", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Professional: Clear, concise, and business-appropriate language that builds trust.", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"We appreciate your inquiry about our [product/service]. At [Company Name], we prioritize quality and reliability in everything we offer.\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Conversational: Friendly and approachable tone that makes customers feel comfortable.", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Thanks for reaching out about our [product/service]! We're excited to help you find exactly what you need.\"", "styles": {"italic": True}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Technical: Precise, detailed communication for specialized audiences.", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Thank you for your inquiry regarding our [technical product]. Our [product] features [specific technical capabilities] designed to optimize performance.\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Standard Responses Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Standard Responses", "styles": {"bold": True}}],
        ),
        
        # # Common Inquiries Subsection
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Product/Service Information", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Thank you for your interest in our [product/service]. [Brief description of features/benefits]. [Additional information on pricing/availability].", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Thank you for your interest in our software subscription service. Our platform includes cloud storage, real-time collaboration tools, and 24/7 technical support. Monthly plans start at $19.99 with a 14-day free trial available.\"", "styles": {"italic": True}}]
        ),
        
        # Policy Questions Subsection 
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Policy Questions", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Our [policy type] policy: [clear, concise explanation with any necessary details].", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Our return policy allows customers to return unused items within 30 days of purchase for a full refund. Items must be in original packaging with receipt. Customized products are non-refundable.\"", "styles": {"italic": True}}]
        ),
        
        # Special Requests Subsection
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Special Requests", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Hello [customer-name], thank you for your request regarding [specific request]. [Clear response about possibility/policy]. [Additional helpful information or alternatives if request cannot be fulfilled].", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"Hello [customer-name], thank you for your request for expedited processing. We can prioritize your order for an additional fee of $15. Alternatively, you might consider our premium membership which includes free expedited processing on all orders.\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Transfer Guidelines Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Transfer Guidelines", "styles": {"bold": True}}],
        ),
        
        # Transfer Process Subsection
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Transfer Process", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "I understand this requires specialized assistance. I'll connect you with our [department name] team who can best help with your [specific issue]. [Optional: estimated wait time or next steps].", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"I understand your concern about this billing discrepancy requires specialized attention. I'll connect you with our billing support team who can best help with your account review. The current wait time is approximately 5 minutes. Is there anything else I should relay to the specialist?\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Disclosures Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Disclosures", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Required legal or compliance statements that should be included in certain interactions:", "styles": {}}]
        ),
        
        # Payment Disclosures Subsection
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Payment Processing", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "[Standard payment disclosure text including processing times, authorization holds, and any relevant fees].", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"A temporary authorization hold of [amount] will be placed on your payment method. This is not a charge but reserves funds for your purchase. The actual charge will process within 1-2 business days, and the hold will be released according to your financial institution's policies.\"", "styles": {"italic": True}}]
        ),
        
        # Privacy Disclosures Subsection
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Data Collection", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "[Standard privacy disclosure explaining what data is being collected and how it will be used].", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Example: \"To process your request, we need to collect [specific data points]. This information is used solely for [specific purpose] and is handled according to our privacy policy, which you can view at [website link].\"", "styles": {"italic": True}}]
        ),

        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Sign-off Messages Section
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Sign-off Messages", "styles": {"bold": True}}],
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Standard sign-off: \"Thank you for choosing [Company Name]. We're here if you need anything else!\"", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Problem resolution: \"I'm glad we were able to resolve your issue regarding [specific topic]. Please don't hesitate to reach out if you have any further questions.\"", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "Follow-up indication: \"We'll process your [request type] right away. You can expect [next steps/timeline]. Is there anything else you need assistance with today?\"", "styles": {}}]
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
            content=[{"type": "text", "text": "• Use the customer's name when available to personalize communication", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• Keep messages concise and focused on addressing the customer's needs", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• For unavailable services or denied requests, always provide alternatives or clear explanations", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• Maintain consistent language and tone across all communication channels", "styles": {}}]
        ),
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[{"type": "text", "text": "• Update messaging templates regularly to reflect current offerings and policies", "styles": {}}]
        ),
    ]
)