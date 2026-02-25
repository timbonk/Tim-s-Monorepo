from agents.types import BlockNote, BlockNoteMarkdown, BlockNoteMarkdownType

DEFAULT_OVERRIDES: BlockNote = BlockNote(
    name="overrides",
    blocks=[
        # Include empty line to start
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),

        # Additional line to make the the placeholder text have some spacing
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        
        # Empty template with comment for guidance
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.COMMENT,
            content=[
                {"type": "text", "text": "Team overrides go here.", "styles": {}}
            ]
        ),

        # Empty paragraph for spacing
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
        # Empty paragraph for spacing
        BlockNoteMarkdown(type=BlockNoteMarkdownType.PARAGRAPH, content=[{"type": "text", "text": "", "styles": {}}]),
    ]
)