import { describe, it, expect, beforeAll } from 'vitest';
import { createServerEditor, type ServerPartialBlock } from './serverBlocknoteSchema';

describe('BlockNote to Markdown conversion for Server/Git with custom schema', () => {
  let editor: ReturnType<typeof createServerEditor>;

  beforeAll(() => {
    editor = createServerEditor();
  });

  describe('Custom inline content - Mention', () => {
    it('should render mention as {@variableName}', async () => {
      const blocks: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [
            { type: 'text', text: 'Hello ', styles: {} },
            { type: 'mention', props: { mention: 'customer_name' } },
            { type: 'text', text: '!', styles: {} },
          ],
        },
      ];

      const markdown = await editor.blocksToMarkdownLossy(blocks);
      expect(markdown).toBe('Hello {@customer_name}!\n');
    });

    it('should render mention with default value when prop is missing', async () => {
      const blocks: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [
            { type: 'text', text: 'Hello ', styles: {} },
            { type: 'mention', props: {} } as any,
          ],
        },
      ];

      const markdown = await editor.blocksToMarkdownLossy(blocks);
      expect(markdown).toBe('Hello {@Unknown}\n');
    });

    it('should render multiple mentions correctly', async () => {
      const blocks: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [
            { type: 'mention', props: { mention: 'first_var' } },
            { type: 'text', text: ' and ', styles: {} },
            { type: 'mention', props: { mention: 'second_var' } },
          ],
        },
      ];

      const markdown = await editor.blocksToMarkdownLossy(blocks);
      expect(markdown).toBe('{@first_var} and {@second_var}\n');
    });

    it('should handle mention with underscore-separated names', async () => {
      const blocks: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [{ type: 'mention', props: { mention: 'user_first_name' } }],
        },
      ];

      const markdown = await editor.blocksToMarkdownLossy(blocks);
      expect(markdown).toBe('{@user_first_name}\n');
    });
  });

  describe('Custom inline content - Action', () => {
    it('should render action as {actionName()}', async () => {
      const blocks: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [
            { type: 'text', text: 'Run ', styles: {} },
            { type: 'action', props: { actionName: 'send_email' } },
            { type: 'text', text: ' now.', styles: {} },
          ],
        },
      ];

      const markdown = await editor.blocksToMarkdownLossy(blocks);
      expect(markdown).toBe('Run {send_email()} now.\n');
    });

    it('should render action with default value when prop is missing', async () => {
      const blocks: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [
            { type: 'text', text: 'Execute ', styles: {} },
            { type: 'action', props: {} } as any,
          ],
        },
      ];

      const markdown = await editor.blocksToMarkdownLossy(blocks);
      expect(markdown).toBe('Execute {Unknown()}\n');
    });

    it('should render multiple actions correctly', async () => {
      const blocks: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [
            { type: 'action', props: { actionName: 'validate_input' } },
            { type: 'text', text: ' then ', styles: {} },
            { type: 'action', props: { actionName: 'process_data' } },
          ],
        },
      ];

      const markdown = await editor.blocksToMarkdownLossy(blocks);
      expect(markdown).toBe('{validate_input()} then {process_data()}\n');
    });

    it('should handle action with snake_case names', async () => {
      const blocks: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [
            {
              type: 'action',
              props: { actionName: 'get_customer_order_history' },
            },
          ],
        },
      ];

      const markdown = await editor.blocksToMarkdownLossy(blocks);
      expect(markdown).toBe('{get_customer_order_history()}\n');
    });
  });

  describe('Custom block - Comment', () => {
    it('should render comment block with // prefix', async () => {
      const blocks: ServerPartialBlock[] = [
        {
          type: 'comment',
          content: [{ type: 'text', text: 'This is a comment', styles: {} }],
        },
      ];

      const markdown = await editor.blocksToMarkdownLossy(blocks);
      expect(markdown).toBe('// This is a comment\n');
    });

    it('should render comment with mentions inside', async () => {
      const blocks: ServerPartialBlock[] = [
        {
          type: 'comment',
          content: [
            { type: 'text', text: 'Note: check ', styles: {} },
            { type: 'mention', props: { mention: 'order_status' } },
          ],
        },
      ];

      const markdown = await editor.blocksToMarkdownLossy(blocks);
      expect(markdown).toBe('// Note: check {@order_status}\n');
    });

    it('should render comment with actions inside', async () => {
      const blocks: ServerPartialBlock[] = [
        {
          type: 'comment',
          content: [
            { type: 'text', text: 'Call ', styles: {} },
            { type: 'action', props: { actionName: 'log_event' } },
            { type: 'text', text: ' here', styles: {} },
          ],
        },
      ];

      const markdown = await editor.blocksToMarkdownLossy(blocks);
      expect(markdown).toBe('// Call {log_event()} here\n');
    });
  });

  describe('Mixed content with custom elements', () => {
    it('should handle paragraph with both mention and action', async () => {
      const blocks: ServerPartialBlock[] = [
        {
          type: 'paragraph',
          content: [
            { type: 'text', text: 'For ', styles: {} },
            { type: 'mention', props: { mention: 'customer_name' } },
            { type: 'text', text: ', run ', styles: {} },
            { type: 'action', props: { actionName: 'lookup_account' } },
            { type: 'text', text: '.', styles: {} },
          ],
        },
      ];

      const markdown = await editor.blocksToMarkdownLossy(blocks);
      expect(markdown).toBe('For {@customer_name}, run {lookup_account()}.\n');
    });
  });
});
