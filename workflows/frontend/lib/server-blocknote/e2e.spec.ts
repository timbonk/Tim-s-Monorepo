/**
 * E2E Round-Trip Tests for BlockNote <-> Markdown Conversion
 *
 * These tests verify that content survives conversion in both directions:
 * - Blocks -> Markdown -> Blocks
 * - Markdown -> Blocks -> Markdown
 *
 * Run with: yarn test
 */

import { describe, it, expect } from 'vitest';
import {
  roundTripBlocksToMarkdown,
  roundTripMarkdownToBlocks,
  normalizeMarkdown,
  styledText,
  link,
  mention,
  action,
  type ServerPartialBlock,
} from './testHelpers';

describe('E2E Round-Trip: Blocks -> Markdown -> Blocks', () => {
  describe('Basic Block Types', () => {
    it('paragraph survives round-trip', async () => {
      const original: ServerPartialBlock[] = [{ type: 'paragraph', content: 'Hello world' }];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('Hello world');
      expect(resultBlocks[0].type).toBe('paragraph');
    });

    it('headings 1-3 survive round-trip', async () => {
      const original: ServerPartialBlock[] = [
        { type: 'heading', props: { level: 1 }, content: 'Heading 1' },
        { type: 'heading', props: { level: 2 }, content: 'Heading 2' },
        { type: 'heading', props: { level: 3 }, content: 'Heading 3' },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('# Heading 1');
      expect(markdown).toContain('## Heading 2');
      expect(markdown).toContain('### Heading 3');
      expect(resultBlocks.filter((b) => b.type === 'heading')).toHaveLength(3);
    });

    it('bullet list survives round-trip', async () => {
      const original: ServerPartialBlock[] = [
        { type: 'bulletListItem', content: 'Item 1' },
        { type: 'bulletListItem', content: 'Item 2' },
        { type: 'bulletListItem', content: 'Item 3' },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('Item 1');
      expect(markdown).toContain('Item 2');
      expect(resultBlocks.some((b) => b.type === 'bulletListItem')).toBe(true);
    });

    it('numbered list survives round-trip', async () => {
      const original: ServerPartialBlock[] = [
        { type: 'numberedListItem', content: 'First' },
        { type: 'numberedListItem', content: 'Second' },
        { type: 'numberedListItem', content: 'Third' },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('First');
      expect(markdown).toContain('Second');
      expect(resultBlocks.some((b) => b.type === 'numberedListItem')).toBe(true);
    });

    it('code block survives round-trip', async () => {
      const original: ServerPartialBlock[] = [
        {
          type: 'codeBlock',
          props: { language: 'javascript' },
          content: 'const x = 1;\nconsole.log(x);',
        },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('```');
      expect(markdown).toContain('const x = 1');
      expect(resultBlocks[0].type).toBe('codeBlock');
    });

    it('blockquote survives round-trip', async () => {
      const original: ServerPartialBlock[] = [{ type: 'quote', content: 'This is a quote' }];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('>');
      expect(resultBlocks.some((b) => b.type === 'quote')).toBe(true);
    });
  });

  describe('Inline Styles', () => {
    it('bold text survives round-trip', async () => {
      const original: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [styledText('normal '), styledText('bold', { bold: true })],
        },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('**bold**');
      const content = resultBlocks[0].content as any[];
      expect(content.some((c: any) => c.styles?.bold)).toBe(true);
    });

    it('italic text survives round-trip', async () => {
      const original: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [styledText('normal '), styledText('italic', { italic: true })],
        },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('*italic*');
      const content = resultBlocks[0].content as any[];
      expect(content.some((c: any) => c.styles?.italic)).toBe(true);
    });

    it('strikethrough survives round-trip', async () => {
      const original: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [styledText('normal '), styledText('strike', { strike: true })],
        },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('~~strike~~');
    });

    it('inline code survives round-trip', async () => {
      const original: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [styledText('use '), styledText('code()', { code: true })],
        },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('`code()`');
    });

    it('link survives round-trip', async () => {
      const original: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [styledText('Visit '), link('Google', 'https://google.com')],
        },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('[Google](https://google.com)');
    });
  });

  describe('Custom Types (Mentions & Actions)', () => {
    it('mention survives round-trip', async () => {
      const original: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [styledText('Hello '), mention('customer_name')],
        },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('{@customer_name}');
      const content = resultBlocks[0].content as any[];
      expect(content.some((c: any) => c.type === 'mention')).toBe(true);
    });

    it('action survives round-trip', async () => {
      const original: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [styledText('Running '), action('lookup_order')],
        },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('{lookup_order()}');
      const content = resultBlocks[0].content as any[];
      expect(content.some((c: any) => c.type === 'action')).toBe(true);
    });

    it('mixed mention and action survive round-trip', async () => {
      const original: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [
            styledText('Hello '),
            mention('customer_name'),
            styledText(', let me '),
            action('check_status'),
            styledText(' for you.'),
          ],
        },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('{@customer_name}');
      expect(markdown).toContain('{check_status()}');
      const content = resultBlocks[0].content as any[];
      expect(content.some((c: any) => c.type === 'mention')).toBe(true);
      expect(content.some((c: any) => c.type === 'action')).toBe(true);
    });
  });

  describe('Complex Documents', () => {
    it('full document structure survives round-trip', async () => {
      const original: ServerPartialBlock[] = [
        { type: 'heading', props: { level: 1 }, content: 'Welcome' },
        {
          type: 'paragraph',
          content: [styledText('Hello '), mention('customer_name')],
        },
        { type: 'heading', props: { level: 2 }, content: 'Steps' },
        { type: 'bulletListItem', content: 'Step 1' },
        { type: 'bulletListItem', content: 'Step 2' },
        { type: 'codeBlock', props: { language: 'bash' }, content: 'npm install' },
        { type: 'quote', content: 'Important note' },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('# Welcome');
      expect(markdown).toContain('{@customer_name}');
      expect(markdown).toContain('## Steps');
      expect(markdown).toContain('Step 1');
      expect(markdown).toContain('npm install');

      const types = resultBlocks.map((b) => b.type);
      expect(types).toContain('heading');
      expect(types).toContain('paragraph');
      expect(types).toContain('bulletListItem');
      expect(types).toContain('codeBlock');
    });
  });

  describe('Comment Blocks (// syntax)', () => {
    it('comment block survives round-trip', async () => {
      const original: ServerPartialBlock[] = [
        { type: 'comment', content: 'This is an internal note' },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('// This is an internal note');
      expect(resultBlocks[0].type).toBe('comment');
    });

    it('comment block with mention survives round-trip', async () => {
      const original: ServerPartialBlock[] = [
        {
          type: 'comment',
          content: [
            styledText('Check '),
            mention('order_status'),
            styledText(' before responding'),
          ],
        },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('// Check {@order_status} before responding');
      expect(resultBlocks[0].type).toBe('comment');
      const content = resultBlocks[0].content as any[];
      expect(content.some((c: any) => c.type === 'mention')).toBe(true);
    });

    it('comment block with action survives round-trip', async () => {
      const original: ServerPartialBlock[] = [
        {
          type: 'comment',
          content: [styledText('Remember to call '), action('log_interaction')],
        },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('// Remember to call {log_interaction()}');
      expect(resultBlocks[0].type).toBe('comment');
      const content = resultBlocks[0].content as any[];
      expect(content.some((c: any) => c.type === 'action')).toBe(true);
    });

    it('multiple comment blocks survive round-trip', async () => {
      const original: ServerPartialBlock[] = [
        { type: 'paragraph', content: 'Regular paragraph' },
        { type: 'comment', content: 'First internal note' },
        { type: 'paragraph', content: 'Another paragraph' },
        { type: 'comment', content: 'Second internal note' },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('// First internal note');
      expect(markdown).toContain('// Second internal note');
      const commentBlocks = resultBlocks.filter((b) => b.type === 'comment');
      expect(commentBlocks).toHaveLength(2);
    });
  });

  describe('Lossy Conversions (Document Expected Behavior)', () => {
    it('underline is stripped but text preserved', async () => {
      const original: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [styledText('underlined', { underline: true })],
        },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('underlined');
      // Underline style is lost
      const content = resultBlocks[0].content as any[];
      const hasUnderline = content.some((c: any) => c.styles?.underline);
      expect(hasUnderline).toBe(false);
    });

    it('textColor is stripped but text preserved', async () => {
      const original: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [styledText('colored', { textColor: 'red' })],
        },
      ];
      const { markdown, resultBlocks } = await roundTripBlocksToMarkdown(original);

      expect(markdown).toContain('colored');
    });
  });
});

describe('E2E Round-Trip: Markdown -> Blocks -> Markdown', () => {
  describe('Basic Markdown', () => {
    it('paragraph survives round-trip', async () => {
      const original = 'Hello world';
      const { blocks, resultMarkdown } = await roundTripMarkdownToBlocks(original);

      expect(blocks[0].type).toBe('paragraph');
      expect(normalizeMarkdown(resultMarkdown)).toContain('Hello world');
    });

    it('headings survive round-trip', async () => {
      const original = `# Heading 1

## Heading 2

### Heading 3`;
      const { resultMarkdown } = await roundTripMarkdownToBlocks(original);

      expect(normalizeMarkdown(resultMarkdown)).toContain('# Heading 1');
      expect(normalizeMarkdown(resultMarkdown)).toContain('## Heading 2');
      expect(normalizeMarkdown(resultMarkdown)).toContain('### Heading 3');
    });

    it('bullet list survives round-trip', async () => {
      const original = `* Item 1
* Item 2
* Item 3`;
      const { resultMarkdown } = await roundTripMarkdownToBlocks(original);

      expect(normalizeMarkdown(resultMarkdown)).toContain('Item 1');
      expect(normalizeMarkdown(resultMarkdown)).toContain('Item 2');
    });

    it('code block survives round-trip', async () => {
      const original = '```javascript\nconst x = 1;\n```';
      const { resultMarkdown } = await roundTripMarkdownToBlocks(original);

      expect(normalizeMarkdown(resultMarkdown)).toContain('const x = 1');
    });
  });

  describe('Inline Formatting', () => {
    it('bold survives round-trip', async () => {
      const original = 'This is **bold** text';
      const { resultMarkdown } = await roundTripMarkdownToBlocks(original);

      expect(normalizeMarkdown(resultMarkdown)).toContain('**bold**');
    });

    it('italic survives round-trip', async () => {
      const original = 'This is *italic* text';
      const { resultMarkdown } = await roundTripMarkdownToBlocks(original);

      expect(normalizeMarkdown(resultMarkdown)).toContain('*italic*');
    });

    it('link survives round-trip', async () => {
      const original = 'Visit [Google](https://google.com)';
      const { resultMarkdown } = await roundTripMarkdownToBlocks(original);

      expect(normalizeMarkdown(resultMarkdown)).toContain('google.com');
    });
  });

  describe('Custom Syntax ({@mentions} and {actions()})', () => {
    it('{@mention} survives round-trip', async () => {
      const original = 'Hello {@customer_name}!';
      const { blocks, resultMarkdown } = await roundTripMarkdownToBlocks(original);

      // Verify it was parsed as mention
      const content = blocks[0].content as any[];
      expect(content.some((c: any) => c.type === 'mention')).toBe(true);

      // Verify it round-trips
      expect(normalizeMarkdown(resultMarkdown)).toContain('{@customer_name}');
    });

    it('{action()} survives round-trip', async () => {
      const original = 'Running {lookup_order()} now';
      const { blocks, resultMarkdown } = await roundTripMarkdownToBlocks(original);

      // Verify it was parsed as action
      const content = blocks[0].content as any[];
      expect(content.some((c: any) => c.type === 'action')).toBe(true);

      // Verify it round-trips
      expect(normalizeMarkdown(resultMarkdown)).toContain('{lookup_order()}');
    });

    it('email addresses are NOT converted to mentions', async () => {
      const original = 'Contact user@example.com';
      const { blocks } = await roundTripMarkdownToBlocks(original);

      // Should not have mention type
      const content = blocks[0].content as any[];
      expect(content.some((c: any) => c.type === 'mention')).toBe(false);
    });

    it('bare @mention (without braces) is NOT converted', async () => {
      const original = 'Hello @customer_name';
      const { blocks } = await roundTripMarkdownToBlocks(original);

      // Should not have mention type
      const content = blocks[0].content as any[];
      expect(content.some((c: any) => c.type === 'mention')).toBe(false);
    });

    it('function with args is NOT converted to action', async () => {
      const original = 'Call func(arg1, arg2)';
      const { blocks } = await roundTripMarkdownToBlocks(original);

      // Should not have action type
      const content = blocks[0].content as any[];
      expect(content.some((c: any) => c.type === 'action')).toBe(false);
    });

    it('{@mention} inside code block is NOT converted', async () => {
      const original = '```\n{@not_a_mention}\n```';
      const { blocks, resultMarkdown } = await roundTripMarkdownToBlocks(original);

      // Code block content should be preserved literally
      expect(resultMarkdown).toContain('{@not_a_mention}');
      // But no mention type should be created
      expect(blocks[0].type).toBe('codeBlock');
    });

    it('{@mention} inside inline code IS converted to mention', async () => {
      const original = 'Use `{@not_a_mention}` in your code';
      const { blocks } = await roundTripMarkdownToBlocks(original);

      // Backtick-wrapped {@mention} should be converted to mention chip
      const content = blocks[0].content as any[];
      expect(
        content.some((c: any) => c.type === 'mention' && c.props.mention === 'not_a_mention'),
      ).toBe(true);
    });

    it('{action()} inside inline code IS converted to action', async () => {
      const original = 'Call `{lookup_order()}` to fetch data';
      const { blocks } = await roundTripMarkdownToBlocks(original);

      // Backtick-wrapped {action()} should be converted to action chip
      const content = blocks[0].content as any[];
      expect(
        content.some((c: any) => c.type === 'action' && c.props.actionName === 'lookup_order'),
      ).toBe(true);
    });

    it('{@mention} inside inline code in bullet list item IS converted to mention', async () => {
      const original = '* Treat `{@primary_calendar_email}` as the default owner calendar';
      const { blocks } = await roundTripMarkdownToBlocks(original);

      const listItem = blocks.find((b) => b.type === 'bulletListItem');
      expect(listItem).toBeDefined();
      const content = listItem!.content as any[];
      // Code-styled {@mention} should be converted to a mention chip
      expect(
        content.some(
          (c: any) => c.type === 'mention' && c.props.mention === 'primary_calendar_email',
        ),
      ).toBe(true);
    });

    it('{action()} inside inline code in bullet list item IS converted to action', async () => {
      const original = '* For questions, call `{list_calendar_events()}`';
      const { blocks } = await roundTripMarkdownToBlocks(original);

      const listItem = blocks.find((b) => b.type === 'bulletListItem');
      expect(listItem).toBeDefined();
      const content = listItem!.content as any[];
      // Code-styled {action()} should be converted to an action chip
      expect(
        content.some(
          (c: any) => c.type === 'action' && c.props.actionName === 'list_calendar_events',
        ),
      ).toBe(true);
    });

    it('full agent policy with inline code mentions/actions in list items are converted', async () => {
      const original = `# Iris Recruiting Rules

## Default Identity

* Treat \`{@primary_calendar_email}\` as the default owner calendar for questions like "my availability".

* Use \`{@default_timezone}\` unless the user provides another timezone.

## Tool Usage Requirements

* For "what is on my calendar" questions, call \`{list_calendar_events()}\`.

* For "when am I free" questions, call \`{get_my_availability()}\`.

* For interview coordination across multiple people, call \`{find_interview_availability()}\`.

* Do not guess availability without calling the relevant tool first.`;

      const { blocks } = await roundTripMarkdownToBlocks(original);

      const allContent = blocks
        .filter((b) => b.type === 'bulletListItem')
        .flatMap((b) => (Array.isArray(b.content) ? b.content : []));

      // Backtick-wrapped mentions should become mention chips
      expect(
        allContent.some(
          (c: any) => c.type === 'mention' && c.props.mention === 'primary_calendar_email',
        ),
      ).toBe(true);
      expect(
        allContent.some((c: any) => c.type === 'mention' && c.props.mention === 'default_timezone'),
      ).toBe(true);

      // Backtick-wrapped actions should become action chips
      expect(
        allContent.some(
          (c: any) => c.type === 'action' && c.props.actionName === 'list_calendar_events',
        ),
      ).toBe(true);
      expect(
        allContent.some(
          (c: any) => c.type === 'action' && c.props.actionName === 'get_my_availability',
        ),
      ).toBe(true);
      expect(
        allContent.some(
          (c: any) => c.type === 'action' && c.props.actionName === 'find_interview_availability',
        ),
      ).toBe(true);
    });
  });

  describe('Complex Documents', () => {
    it('README-style document survives round-trip', async () => {
      const original = `# Project Name

A brief description.

## Installation

\`\`\`bash
npm install project
\`\`\`

## Usage

* Step 1
* Step 2
* Step 3

> **Note:** Important info`;

      const { resultMarkdown } = await roundTripMarkdownToBlocks(original);
      const normalized = normalizeMarkdown(resultMarkdown);

      expect(normalized).toContain('# Project Name');
      expect(normalized).toContain('## Installation');
      expect(normalized).toContain('npm install');
      expect(normalized).toContain('Step 1');
    });

    it('agent policy with mentions and actions survives round-trip', async () => {
      const original = `# Customer Support Policy

Hello {@customer_name}!

Let me {check_order_status()} for you.

## Steps

1. Verify customer identity
2. Look up the order using {lookup_order()}
3. Provide status update`;

      const { resultMarkdown } = await roundTripMarkdownToBlocks(original);
      const normalized = normalizeMarkdown(resultMarkdown);

      expect(normalized).toContain('{@customer_name}');
      expect(normalized).toContain('{check_order_status()}');
      expect(normalized).toContain('{lookup_order()}');
    });
  });

  describe('Comment Syntax (// prefix)', () => {
    it('// syntax is parsed as comment block', async () => {
      const original = '// This is an internal note';
      const { blocks } = await roundTripMarkdownToBlocks(original);

      expect(blocks[0].type).toBe('comment');
    });

    it('// comment survives round-trip', async () => {
      const original = '// This is an internal note';
      const { blocks, resultMarkdown } = await roundTripMarkdownToBlocks(original);

      expect(blocks[0].type).toBe('comment');
      expect(normalizeMarkdown(resultMarkdown)).toContain('// This is an internal note');
    });

    it('// comment with mention survives round-trip', async () => {
      const original = '// Check {@order_status} before responding';
      const { blocks, resultMarkdown } = await roundTripMarkdownToBlocks(original);

      expect(blocks[0].type).toBe('comment');
      const content = blocks[0].content as any[];
      expect(content.some((c: any) => c.type === 'mention')).toBe(true);
      expect(normalizeMarkdown(resultMarkdown)).toContain(
        '// Check {@order_status} before responding',
      );
    });

    it('// comment with action survives round-trip', async () => {
      const original = '// Remember to call {log_interaction()}';
      const { blocks, resultMarkdown } = await roundTripMarkdownToBlocks(original);

      expect(blocks[0].type).toBe('comment');
      const content = blocks[0].content as any[];
      expect(content.some((c: any) => c.type === 'action')).toBe(true);
      expect(normalizeMarkdown(resultMarkdown)).toContain(
        '// Remember to call {log_interaction()}',
      );
    });

    it('mixed content with // comments survives round-trip', async () => {
      const original = `# Policy

Regular paragraph here.

// Internal note: review quarterly

Another paragraph.

// TODO: Add more examples`;

      const { blocks, resultMarkdown } = await roundTripMarkdownToBlocks(original);

      const commentBlocks = blocks.filter((b) => b.type === 'comment');
      expect(commentBlocks).toHaveLength(2);

      const normalized = normalizeMarkdown(resultMarkdown);
      expect(normalized).toContain('// Internal note: review quarterly');
      expect(normalized).toContain('// TODO: Add more examples');
    });
  });

  describe('List followed by heading (no blank line)', () => {
    it('heading after list without blank line is parsed correctly', async () => {
      // This is a common scenario where markdown doesn't have proper paragraph breaks
      const original = `- item 1
- item 2
## Section Header`;
      const { blocks } = await roundTripMarkdownToBlocks(original);

      // Verify heading is NOT absorbed into the list
      const types = blocks.map((b) => b.type);
      expect(types).toContain('heading');
      expect(types.filter((t) => t === 'bulletListItem')).toHaveLength(2);

      // The heading should be a top-level block, not nested
      const headingBlock = blocks.find((b) => b.type === 'heading');
      expect(headingBlock).toBeDefined();
    });

    it('heading after numbered list without blank line is parsed correctly', async () => {
      const original = `1. First
2. Second
## Next Section`;
      const { blocks } = await roundTripMarkdownToBlocks(original);

      const types = blocks.map((b) => b.type);
      expect(types).toContain('heading');
      expect(types.filter((t) => t === 'numberedListItem')).toHaveLength(2);
    });

    it('paragraph after list without blank line is handled', async () => {
      const original = `- item 1
- item 2
This is a paragraph`;
      const { blocks } = await roundTripMarkdownToBlocks(original);

      const types = blocks.map((b) => b.type);
      // Check that paragraph content exists somewhere in the parsed result
      const allText = blocks
        .flatMap((b) =>
          Array.isArray(b.content)
            ? b.content.map((c: any) => c.text || '')
            : typeof b.content === 'string'
              ? [b.content]
              : [],
        )
        .join(' ');
      expect(allText).toContain('This is a paragraph');
    });

    it('nested list followed by heading is handled', async () => {
      const original = `- item 1
  - nested item
- item 2
## Section Header`;
      const { blocks } = await roundTripMarkdownToBlocks(original);

      const types = blocks.map((b) => b.type);
      expect(types).toContain('heading');
    });
  });

  describe('Unsupported Media Types (Dropped During Parse)', () => {
    it('image in markdown is silently dropped', async () => {
      const original = 'Before\n\n![Alt](https://example.com/img.png)\n\nAfter';
      const { blocks } = await roundTripMarkdownToBlocks(original);

      // Image is dropped, only text paragraphs remain
      const types = blocks.map((b) => b.type);
      expect(types).not.toContain('image');
      expect(types).toEqual(['paragraph', 'paragraph']);

      // Content before and after is preserved
      const content = blocks.flatMap((b) =>
        Array.isArray(b.content) ? b.content.map((c: any) => c.text).filter(Boolean) : [],
      );
      expect(content).toContain('Before');
      expect(content).toContain('After');
    });

    it('video link in markdown is not converted to video block', async () => {
      const original = 'Watch this: https://example.com/video.mp4';
      const { blocks } = await roundTripMarkdownToBlocks(original);

      const types = blocks.map((b) => b.type);
      expect(types).not.toContain('video');
    });

    it('audio link in markdown is not converted to audio block', async () => {
      const original = 'Listen: https://example.com/audio.mp3';
      const { blocks } = await roundTripMarkdownToBlocks(original);

      const types = blocks.map((b) => b.type);
      expect(types).not.toContain('audio');
    });

    it('file link in markdown is not converted to file block', async () => {
      const original = 'Download: https://example.com/doc.pdf';
      const { blocks } = await roundTripMarkdownToBlocks(original);

      const types = blocks.map((b) => b.type);
      expect(types).not.toContain('file');
    });
  });
});
