import { describe, it, expect } from 'vitest';
import {
  convertMentionsInContent,
  convertActionsInContent,
  processBlocksWithCustomInlineContent,
} from './markdownToBlocks';

describe('Markdown Converters', () => {
  describe('convertMentionsInContent', () => {
    it('converts single {@mention} in text', () => {
      const content = [{ type: 'text', text: 'Hello {@customer_name}!' }];
      const result = convertMentionsInContent(content);

      expect(result).toHaveLength(3);
      expect(result[0]).toEqual({ type: 'text', text: 'Hello ', styles: {} });
      expect(result[1]).toEqual({
        type: 'mention',
        props: { mention: 'customer_name' },
      });
      expect(result[2]).toEqual({ type: 'text', text: '!', styles: {} });
    });

    it('converts multiple {@mentions} in text', () => {
      const content = [{ type: 'text', text: '{@first} and {@second}' }];
      const result = convertMentionsInContent(content);

      expect(result).toHaveLength(3);
      expect(result[0]).toEqual({
        type: 'mention',
        props: { mention: 'first' },
      });
      expect(result[1]).toEqual({ type: 'text', text: ' and ', styles: {} });
      expect(result[2]).toEqual({
        type: 'mention',
        props: { mention: 'second' },
      });
    });

    it('preserves text without mentions', () => {
      const content = [{ type: 'text', text: 'No mentions here' }];
      const result = convertMentionsInContent(content);

      expect(result).toHaveLength(1);
      // Normalized to BlockNote format with styles
      expect(result[0]).toEqual({
        type: 'text',
        text: 'No mentions here',
        styles: {},
      });
    });

    it('converts code-styled text that is entirely a {@mention}', () => {
      const content = [{ type: 'text', text: '{@customer_name}', styles: { code: true } }];
      const result = convertMentionsInContent(content);

      expect(result).toHaveLength(1);
      expect(result[0]).toEqual({
        type: 'mention',
        props: { mention: 'customer_name' },
      });
    });

    it('keeps code-styled text with mixed content containing {@mention}', () => {
      const content = [{ type: 'text', text: 'use {@customer_name} here', styles: { code: true } }];
      const result = convertMentionsInContent(content);

      expect(result).toHaveLength(1);
      expect(result[0]).toEqual({
        type: 'text',
        text: 'use {@customer_name} here',
        styles: { code: true },
      });
    });

    it('converts {@mention} with underscores', () => {
      const content = [{ type: 'text', text: '{@customer_first_name}' }];
      const result = convertMentionsInContent(content);

      expect(result).toHaveLength(1);
      expect(result[0]).toEqual({
        type: 'mention',
        props: { mention: 'customer_first_name' },
      });
    });

    it('filters mentions against allowed list', () => {
      const content = [{ type: 'text', text: '{@allowed} and {@denied}' }];
      const result = convertMentionsInContent(content, ['allowed']);

      expect(result).toHaveLength(3);
      expect(result[0]).toEqual({
        type: 'mention',
        props: { mention: 'allowed' },
      });
      expect(result[1]).toEqual({ type: 'text', text: ' and ', styles: {} });
      expect(result[2]).toEqual({
        type: 'text',
        text: '{@denied}',
        styles: {},
      });
    });

    it('handles empty content array', () => {
      const result = convertMentionsInContent([]);
      expect(result).toHaveLength(0);
    });

    it('handles non-text content', () => {
      const content = [{ type: 'link', href: 'http://example.com' }];
      const result = convertMentionsInContent(content);

      expect(result).toHaveLength(1);
      expect(result[0]).toEqual({ type: 'link', href: 'http://example.com' });
    });

    it('preserves styles on surrounding text', () => {
      const content = [{ type: 'text', text: 'Hello {@name}!', styles: { bold: true } }];
      const result = convertMentionsInContent(content);

      expect(result[0]).toEqual({
        type: 'text',
        text: 'Hello ',
        styles: { bold: true },
      });
      expect(result[2]).toEqual({
        type: 'text',
        text: '!',
        styles: { bold: true },
      });
    });

    it('does not convert email addresses', () => {
      const content = [{ type: 'text', text: 'Contact user@example.com for help' }];
      const result = convertMentionsInContent(content);

      // Should remain unchanged - no {@} pattern (normalized with styles)
      expect(result).toHaveLength(1);
      expect(result[0]).toEqual({
        type: 'text',
        text: 'Contact user@example.com for help',
        styles: {},
      });
    });
  });

  describe('convertActionsInContent', () => {
    it('converts single {action()} in text', () => {
      const content = [{ type: 'text', text: 'Running {lookup_order()} now' }];
      const result = convertActionsInContent(content);

      expect(result).toHaveLength(3);
      expect(result[0]).toEqual({ type: 'text', text: 'Running ', styles: {} });
      expect(result[1]).toEqual({
        type: 'action',
        props: { actionName: 'lookup_order' },
      });
      expect(result[2]).toEqual({ type: 'text', text: ' now', styles: {} });
    });

    it('converts multiple {actions()} in text', () => {
      const content = [{ type: 'text', text: '{action1()} then {action2()}' }];
      const result = convertActionsInContent(content);

      expect(result).toHaveLength(3);
      expect(result[0]).toEqual({
        type: 'action',
        props: { actionName: 'action1' },
      });
      expect(result[1]).toEqual({ type: 'text', text: ' then ', styles: {} });
      expect(result[2]).toEqual({
        type: 'action',
        props: { actionName: 'action2' },
      });
    });

    it('preserves text without actions', () => {
      const content = [{ type: 'text', text: 'No actions here' }];
      const result = convertActionsInContent(content);

      expect(result).toHaveLength(1);
      // Normalized to BlockNote format with styles
      expect(result[0]).toEqual({
        type: 'text',
        text: 'No actions here',
        styles: {},
      });
    });

    it('converts code-styled text that is entirely an {action()}', () => {
      const content = [{ type: 'text', text: '{lookup_order()}', styles: { code: true } }];
      const result = convertActionsInContent(content);

      expect(result).toHaveLength(1);
      expect(result[0]).toEqual({
        type: 'action',
        props: { actionName: 'lookup_order' },
      });
    });

    it('keeps code-styled text with mixed content containing {action()}', () => {
      const content = [{ type: 'text', text: 'call {lookup_order()} now', styles: { code: true } }];
      const result = convertActionsInContent(content);

      expect(result).toHaveLength(1);
      expect(result[0]).toEqual({
        type: 'text',
        text: 'call {lookup_order()} now',
        styles: { code: true },
      });
    });

    it('does not convert functions with arguments', () => {
      const content = [{ type: 'text', text: 'Call {func(arg)}' }];
      const result = convertActionsInContent(content);

      // {func(arg)} doesn't match {name()} pattern (normalized with styles)
      expect(result).toHaveLength(1);
      expect(result[0]).toEqual({
        type: 'text',
        text: 'Call {func(arg)}',
        styles: {},
      });
    });

    it('does not convert functions without braces', () => {
      const content = [{ type: 'text', text: 'Call func()' }];
      const result = convertActionsInContent(content);

      // No braces, so not converted (normalized with styles)
      expect(result).toHaveLength(1);
      expect(result[0]).toEqual({
        type: 'text',
        text: 'Call func()',
        styles: {},
      });
    });

    it('filters actions against allowed list', () => {
      const content = [{ type: 'text', text: '{allowed()} and {denied()}' }];
      const result = convertActionsInContent(content, ['allowed']);

      expect(result).toHaveLength(3);
      expect(result[0]).toEqual({
        type: 'action',
        props: { actionName: 'allowed' },
      });
      expect(result[1]).toEqual({ type: 'text', text: ' and ', styles: {} });
      expect(result[2]).toEqual({
        type: 'text',
        text: '{denied()}',
        styles: {},
      });
    });

    it('handles action with underscores', () => {
      const content = [{ type: 'text', text: '{send_confirmation_email()}' }];
      const result = convertActionsInContent(content);

      expect(result).toHaveLength(1);
      expect(result[0]).toEqual({
        type: 'action',
        props: { actionName: 'send_confirmation_email' },
      });
    });
  });

  describe('processBlocksWithCustomInlineContent', () => {
    it('processes mentions and actions in paragraph', () => {
      const blocks = [
        {
          type: 'paragraph',
          content: [{ type: 'text', text: 'Hello {@customer} {check_status()}' }],
        },
      ];
      const result = processBlocksWithCustomInlineContent({ blocks: blocks });

      expect(result[0].content).toHaveLength(4);
      expect((result[0].content as unknown[])[0]).toEqual({
        type: 'text',
        text: 'Hello ',
        styles: {},
      });
      expect((result[0].content as unknown[])[1]).toEqual({
        type: 'mention',
        props: { mention: 'customer' },
      });
      expect((result[0].content as unknown[])[2]).toEqual({
        type: 'text',
        text: ' ',
        styles: {},
      });
      expect((result[0].content as unknown[])[3]).toEqual({
        type: 'action',
        props: { actionName: 'check_status' },
      });
    });

    it('skips codeBlock content', () => {
      const blocks = [
        {
          type: 'codeBlock',
          content: [{ type: 'text', text: '{@customer} {action()}' }],
        },
      ];
      const result = processBlocksWithCustomInlineContent({ blocks: blocks });

      // Content should be unchanged
      expect(result[0].content).toEqual([{ type: 'text', text: '{@customer} {action()}' }]);
    });

    it('processes children recursively', () => {
      const blocks = [
        {
          type: 'bulletListItem',
          content: [{ type: 'text', text: '{@parent}' }],
          children: [
            {
              type: 'bulletListItem',
              content: [{ type: 'text', text: '{@child}' }],
              children: [],
            },
          ],
        },
      ];
      const result = processBlocksWithCustomInlineContent({ blocks: blocks });

      // Parent processed
      expect((result[0].content as unknown[])[0]).toEqual({
        type: 'mention',
        props: { mention: 'parent' },
      });

      // Child processed
      expect((result[0].children![0].content as unknown[])[0]).toEqual({
        type: 'mention',
        props: { mention: 'child' },
      });
    });

    it('respects allowed mentions list', () => {
      const blocks = [
        {
          type: 'paragraph',
          content: [{ type: 'text', text: '{@allowed} {@denied}' }],
        },
      ];
      const result = processBlocksWithCustomInlineContent({
        blocks: blocks,
        availableMentions: ['allowed'],
        availableActions: [],
      });

      const content = result[0].content as unknown[];
      expect(content[0]).toEqual({
        type: 'mention',
        props: { mention: 'allowed' },
      });
      expect(content[2]).toEqual({
        type: 'text',
        text: '{@denied}',
        styles: {},
      });
    });

    it('respects allowed actions list', () => {
      const blocks = [
        {
          type: 'paragraph',
          content: [{ type: 'text', text: '{allowed()} {denied()}' }],
        },
      ];
      const result = processBlocksWithCustomInlineContent({
        blocks: blocks,
        availableMentions: [],
        availableActions: ['allowed'],
      });

      const content = result[0].content as unknown[];
      expect(content[0]).toEqual({
        type: 'action',
        props: { actionName: 'allowed' },
      });
      expect(content[2]).toEqual({
        type: 'text',
        text: '{denied()}',
        styles: {},
      });
    });

    it('handles empty blocks array', () => {
      const result = processBlocksWithCustomInlineContent({ blocks: [] });
      expect(result).toEqual([]);
    });

    it('handles blocks without content', () => {
      const blocks = [{ type: 'paragraph' }];
      const result = processBlocksWithCustomInlineContent({ blocks: blocks });
      expect(result[0].type).toBe('paragraph');
    });

    it('handles mixed content types', () => {
      const blocks = [
        {
          type: 'paragraph',
          content: [
            { type: 'text', text: 'Hello {@customer}' },
            { type: 'link', href: 'http://example.com' },
          ],
        },
      ];
      const result = processBlocksWithCustomInlineContent({ blocks: blocks });

      // Text processed, link preserved
      expect((result[0].content as unknown[])[0]).toEqual({
        type: 'text',
        text: 'Hello ',
        styles: {},
      });
      expect((result[0].content as unknown[])[1]).toEqual({
        type: 'mention',
        props: { mention: 'customer' },
      });
      expect((result[0].content as unknown[])[2]).toEqual({
        type: 'link',
        href: 'http://example.com',
      });
    });

    it('converts code-styled {@mention} in bulletListItem to mention', () => {
      const blocks = [
        {
          type: 'bulletListItem',
          content: [
            { type: 'text', text: 'Treat ', styles: {} },
            { type: 'text', text: '{@primary_calendar_email}', styles: { code: true } },
            { type: 'text', text: ' as the default calendar', styles: {} },
          ],
        },
      ];
      const result = processBlocksWithCustomInlineContent({ blocks: blocks });

      const content = result[0].content as unknown[];
      expect(content).toHaveLength(3);
      expect(content[1]).toEqual({
        type: 'mention',
        props: { mention: 'primary_calendar_email' },
      });
    });

    it('converts code-styled {action()} in bulletListItem to action', () => {
      const blocks = [
        {
          type: 'bulletListItem',
          content: [
            { type: 'text', text: 'Call ', styles: {} },
            { type: 'text', text: '{list_calendar_events()}', styles: { code: true } },
            { type: 'text', text: ' to check', styles: {} },
          ],
        },
      ];
      const result = processBlocksWithCustomInlineContent({ blocks: blocks });

      const content = result[0].content as unknown[];
      expect(content).toHaveLength(3);
      expect(content[1]).toEqual({
        type: 'action',
        props: { actionName: 'list_calendar_events' },
      });
    });

    it('converts both code and non-code mentions in same bulletListItem', () => {
      const blocks = [
        {
          type: 'bulletListItem',
          content: [
            { type: 'text', text: 'Use {@customer_name} and ', styles: {} },
            { type: 'text', text: '{@code_var}', styles: { code: true } },
          ],
        },
      ];
      const result = processBlocksWithCustomInlineContent({ blocks: blocks });

      const content = result[0].content as unknown[];
      // Both should be converted to mentions
      expect(
        content.some((c: any) => c.type === 'mention' && c.props.mention === 'customer_name'),
      ).toBe(true);
      expect(content.some((c: any) => c.type === 'mention' && c.props.mention === 'code_var')).toBe(
        true,
      );
    });
  });
});
