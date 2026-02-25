import { describe, it, expect } from 'vitest';
import { validateForMarkdown } from './markdownValidator';

describe('Markdown Validator', () => {
  describe('Valid Content', () => {
    it('accepts empty document', () => {
      const result = validateForMarkdown([]);
      expect(result.valid).toBe(true);
      expect(result.errors).toHaveLength(0);
    });

    it('accepts simple paragraph', () => {
      const result = validateForMarkdown([
        { type: 'paragraph', content: [{ type: 'text', text: 'Hello' }] },
      ]);
      expect(result.valid).toBe(true);
    });

    it('accepts headings 1-3', () => {
      const result = validateForMarkdown([
        {
          type: 'heading',
          props: { level: 1 },
          content: [{ type: 'text', text: 'H1' }],
        },
        {
          type: 'heading',
          props: { level: 2 },
          content: [{ type: 'text', text: 'H2' }],
        },
        {
          type: 'heading',
          props: { level: 3 },
          content: [{ type: 'text', text: 'H3' }],
        },
      ]);
      expect(result.valid).toBe(true);
    });

    it('accepts bullet and numbered lists', () => {
      const result = validateForMarkdown([
        {
          type: 'bulletListItem',
          content: [{ type: 'text', text: 'Bullet' }],
        },
        {
          type: 'numberedListItem',
          content: [{ type: 'text', text: 'Number' }],
        },
      ]);
      expect(result.valid).toBe(true);
    });

    it('accepts check list items', () => {
      const result = validateForMarkdown([
        {
          type: 'checkListItem',
          props: { checked: false },
          content: [{ type: 'text', text: 'Todo' }],
        },
        {
          type: 'checkListItem',
          props: { checked: true },
          content: [{ type: 'text', text: 'Done' }],
        },
      ]);
      expect(result.valid).toBe(true);
    });

    it('accepts code blocks', () => {
      const result = validateForMarkdown([
        {
          type: 'codeBlock',
          props: { language: 'typescript' },
          content: 'const x = 1;',
        },
      ]);
      expect(result.valid).toBe(true);
    });

    it('accepts safe inline styles', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          content: [
            { type: 'text', text: 'bold', styles: { bold: true } },
            { type: 'text', text: 'italic', styles: { italic: true } },
            { type: 'text', text: 'strike', styles: { strike: true } },
            { type: 'text', text: 'code', styles: { code: true } },
          ],
        },
      ]);
      expect(result.valid).toBe(true);
    });

    it('accepts valid mentions', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          content: [
            { type: 'mention', props: { mention: 'customer_name' } },
            { type: 'mention', props: { mention: '_private' } },
            { type: 'mention', props: { mention: 'var123' } },
          ],
        },
      ]);
      expect(result.valid).toBe(true);
    });

    it('accepts valid actions', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          content: [
            { type: 'action', props: { actionName: 'lookup_order' } },
            { type: 'action', props: { actionName: '_internal' } },
            { type: 'action', props: { actionName: 'action2' } },
          ],
        },
      ]);
      expect(result.valid).toBe(true);
    });

    it('accepts nested children', () => {
      const result = validateForMarkdown([
        {
          type: 'bulletListItem',
          content: [{ type: 'text', text: 'Parent' }],
          children: [
            {
              type: 'bulletListItem',
              content: [{ type: 'text', text: 'Child' }],
              children: [],
            },
          ],
        },
      ]);
      expect(result.valid).toBe(true);
    });
  });

  describe('Forbidden Block Types', () => {
    it('rejects image blocks', () => {
      const result = validateForMarkdown([
        { type: 'image', props: { url: 'http://example.com/img.png' } },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('image');
    });

    it('rejects video blocks', () => {
      const result = validateForMarkdown([
        { type: 'video', props: { url: 'http://example.com/vid.mp4' } },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('video');
    });

    it('rejects audio blocks', () => {
      const result = validateForMarkdown([
        { type: 'audio', props: { url: 'http://example.com/audio.mp3' } },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('audio');
    });

    it('rejects file blocks', () => {
      const result = validateForMarkdown([
        { type: 'file', props: { url: 'http://example.com/doc.pdf' } },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('file');
    });
  });

  describe('Lossy Block Types', () => {
    it('rejects toggleListItem', () => {
      const result = validateForMarkdown([
        {
          type: 'toggleListItem',
          content: [{ type: 'text', text: 'Toggle' }],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('toggleListItem');
    });

    it('accepts comment blocks (they survive via // syntax)', () => {
      const result = validateForMarkdown([
        {
          type: 'comment',
          content: [{ type: 'text', text: 'Internal note' }],
        },
      ]);
      expect(result.valid).toBe(true);
    });
  });

  describe('Lossy Block Props', () => {
    it('rejects non-default textColor', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          props: { textColor: 'red' },
          content: [{ type: 'text', text: 'Red' }],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('Text color');
    });

    it('accepts default textColor', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          props: { textColor: 'default' },
          content: [{ type: 'text', text: 'Default' }],
        },
      ]);
      expect(result.valid).toBe(true);
    });

    it('rejects non-default backgroundColor', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          props: { backgroundColor: 'yellow' },
          content: [{ type: 'text', text: 'Yellow' }],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('Background color');
    });

    it('accepts default backgroundColor', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          props: { backgroundColor: 'default' },
          content: [{ type: 'text', text: 'Default' }],
        },
      ]);
      expect(result.valid).toBe(true);
    });

    it('rejects non-left textAlignment', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          props: { textAlignment: 'center' },
          content: [{ type: 'text', text: 'Center' }],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('Text alignment');
    });

    it('accepts left textAlignment', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          props: { textAlignment: 'left' },
          content: [{ type: 'text', text: 'Left' }],
        },
      ]);
      expect(result.valid).toBe(true);
    });

    it('rejects isToggleable', () => {
      const result = validateForMarkdown([
        {
          type: 'heading',
          props: { level: 1, isToggleable: true },
          content: [{ type: 'text', text: 'Toggle Heading' }],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('Toggle behavior');
    });
  });

  describe('Lossy Inline Styles', () => {
    it('rejects underline', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          content: [{ type: 'text', text: 'Underlined', styles: { underline: true } }],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('Underline');
    });

    it('rejects inline textColor', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          content: [{ type: 'text', text: 'Colored', styles: { textColor: 'blue' } }],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('Text color');
    });

    it('rejects inline backgroundColor', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          content: [
            {
              type: 'text',
              text: 'Highlighted',
              styles: { backgroundColor: 'yellow' },
            },
          ],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('Background color');
    });
  });

  describe('Children on Non-List Blocks', () => {
    it('rejects paragraph with children', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          content: [{ type: 'text', text: 'Parent' }],
          children: [
            {
              type: 'paragraph',
              content: [{ type: 'text', text: 'Child' }],
            },
          ],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('paragraph');
      expect(result.errors[0].message).toContain('un-nested');
    });

    it('rejects heading with children', () => {
      const result = validateForMarkdown([
        {
          type: 'heading',
          props: { level: 1 },
          content: [{ type: 'text', text: 'Title' }],
          children: [
            {
              type: 'paragraph',
              content: [{ type: 'text', text: 'Child' }],
            },
          ],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('heading');
      expect(result.errors[0].message).toContain('un-nested');
    });

    it('rejects quote with children', () => {
      const result = validateForMarkdown([
        {
          type: 'quote',
          content: [{ type: 'text', text: 'Quote' }],
          children: [
            {
              type: 'paragraph',
              content: [{ type: 'text', text: 'Child' }],
            },
          ],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('quote');
      expect(result.errors[0].message).toContain('un-nested');
    });

    it('rejects codeBlock with children', () => {
      const result = validateForMarkdown([
        {
          type: 'codeBlock',
          content: 'const x = 1;',
          children: [
            {
              type: 'paragraph',
              content: [{ type: 'text', text: 'Child' }],
            },
          ],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('codeBlock');
      expect(result.errors[0].message).toContain('un-nested');
    });

    it('accepts bulletListItem with children', () => {
      const result = validateForMarkdown([
        {
          type: 'bulletListItem',
          content: [{ type: 'text', text: 'Parent' }],
          children: [
            {
              type: 'bulletListItem',
              content: [{ type: 'text', text: 'Child' }],
            },
          ],
        },
      ]);
      expect(result.valid).toBe(true);
    });

    it('accepts numberedListItem with children', () => {
      const result = validateForMarkdown([
        {
          type: 'numberedListItem',
          content: [{ type: 'text', text: 'Parent' }],
          children: [
            {
              type: 'numberedListItem',
              content: [{ type: 'text', text: 'Child' }],
            },
          ],
        },
      ]);
      expect(result.valid).toBe(true);
    });

    it('accepts checkListItem with children', () => {
      const result = validateForMarkdown([
        {
          type: 'checkListItem',
          props: { checked: false },
          content: [{ type: 'text', text: 'Parent' }],
          children: [
            {
              type: 'checkListItem',
              props: { checked: true },
              content: [{ type: 'text', text: 'Child' }],
            },
          ],
        },
      ]);
      expect(result.valid).toBe(true);
    });

    it('accepts blocks with empty children array', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          content: [{ type: 'text', text: 'No children' }],
          children: [],
        },
      ]);
      expect(result.valid).toBe(true);
    });

    it('accepts blocks without children property', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          content: [{ type: 'text', text: 'No children prop' }],
        },
      ]);
      expect(result.valid).toBe(true);
    });
  });

  describe('Invalid Custom Types', () => {
    it('rejects mention starting with number', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          content: [{ type: 'mention', props: { mention: '123abc' } }],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('Invalid mention name');
    });

    it('rejects mention with spaces', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          content: [{ type: 'mention', props: { mention: 'has space' } }],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('Invalid mention name');
    });

    it('rejects mention with special characters', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          content: [{ type: 'mention', props: { mention: 'has-dash' } }],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('Invalid mention name');
    });

    it('rejects action starting with number', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          content: [{ type: 'action', props: { actionName: '123action' } }],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('Invalid action name');
    });

    it('rejects empty mention name', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          content: [{ type: 'mention', props: { mention: '' } }],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('Invalid mention name');
    });

    it('rejects missing mention prop', () => {
      const result = validateForMarkdown([
        {
          type: 'paragraph',
          content: [{ type: 'mention', props: {} }],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].message).toContain('Invalid mention name');
    });
  });

  describe('Multiple Errors', () => {
    it('collects all errors from document', () => {
      const result = validateForMarkdown([
        { type: 'image', props: { url: 'http://example.com/img.png' } },
        {
          type: 'paragraph',
          props: { textColor: 'red' },
          content: [{ type: 'text', text: 'Red' }],
        },
        {
          type: 'paragraph',
          content: [{ type: 'text', text: 'Underlined', styles: { underline: true } }],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors.length).toBe(3);
    });

    it('includes correct paths in errors', () => {
      const result = validateForMarkdown([
        {
          type: 'bulletListItem',
          content: [{ type: 'text', text: 'Parent' }],
          children: [
            {
              type: 'bulletListItem',
              content: [
                {
                  type: 'text',
                  text: 'Underlined',
                  styles: { underline: true },
                },
              ],
            },
          ],
        },
      ]);
      expect(result.valid).toBe(false);
      expect(result.errors[0].path).toBe('blocks[0].children[0].content[0]');
    });
  });
});
