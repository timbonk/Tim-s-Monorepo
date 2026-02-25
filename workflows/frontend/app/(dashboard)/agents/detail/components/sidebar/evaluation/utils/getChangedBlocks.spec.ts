import { describe, it, expect } from 'vitest';
import { getChangedBlocks } from './getChangedBlocks';
import { BlockType, type AppPartialBlock } from '@/lib/blocknote/schema';

const sampleJson: AppPartialBlock[] = [
  {
    id: 'f6137c73-32fb-4c59-8880-cc2039d45717',
    type: BlockType.PARAGRAPH,
    props: {
      textColor: 'default',
      backgroundColor: 'default',
    },
    content: [{ type: 'text', text: 'Paragraph 1', styles: {} }],
    children: [],
  },
  {
    id: 'a82afda6-7703-4a68-97b0-ed0cffb85685',
    type: BlockType.NUMBERED_LIST_ITEM,
    props: {
      textColor: 'default',
      backgroundColor: 'default',
    },
    content: [{ type: 'text', text: 'First item', styles: {} }],
    children: [
      {
        id: '500af49c-376d-4be1-8114-e5dd7f1109c8',
        type: BlockType.NUMBERED_LIST_ITEM,
        props: {
          textColor: 'default',
          backgroundColor: 'default',
        },
        content: [{ type: 'text', text: 'Nested item', styles: {} }],
        children: [],
      },
    ],
  },
  {
    id: '8603f5ae-b94e-440a-92f6-4abbe2135d4c',
    type: BlockType.NUMBERED_LIST_ITEM,
    props: {
      textColor: 'default',
      backgroundColor: 'default',
    },
    content: [{ type: 'text', text: 'Second item', styles: {} }],
    children: [],
  },
];

describe('getChangedBlocks', () => {
  it('should detect a simple modification', () => {
    const before = JSON.parse(JSON.stringify(sampleJson));
    const after = JSON.parse(JSON.stringify(sampleJson));
    after[0].content[0].text = 'Paragraph 1 modified';

    const { original, modified } = getChangedBlocks(before, after);
    expect(original).toContain('Paragraph 1');
    expect(modified).toContain('Paragraph 1 modified');
  });

  it('should detect an addition', () => {
    const before = JSON.parse(JSON.stringify(sampleJson));
    const after = JSON.parse(JSON.stringify(sampleJson));
    after.push({
      id: 'new-id',
      type: BlockType.PARAGRAPH,
      props: {},
      content: [{ type: 'text', text: 'New paragraph', styles: {} }],
      children: [],
    });

    const { original, modified } = getChangedBlocks(before, after);
    expect(original).not.toContain('New paragraph');
    expect(modified).toContain('New paragraph');
  });

  it('should detect a deletion', () => {
    const before = JSON.parse(JSON.stringify(sampleJson));
    const after = JSON.parse(JSON.stringify(sampleJson));
    after.splice(1, 1);

    const { original, modified } = getChangedBlocks(before, after);
    expect(original).toContain('First item');
    expect(modified).not.toContain('First item');
  });

  it('should handle nested changes', () => {
    const before = JSON.parse(JSON.stringify(sampleJson));
    const after = JSON.parse(JSON.stringify(sampleJson));
    after[1].children[0].content[0].text = 'Nested item modified';

    const { original, modified } = getChangedBlocks(before, after);
    expect(original).toContain('Nested item');
    expect(modified).toContain('Nested item modified');
  });

  it('should correctly indent nested items', () => {
    const before: AppPartialBlock[] = [];
    const after = JSON.parse(JSON.stringify(sampleJson));
    const { modified } = getChangedBlocks(before, after);
    expect(modified).toContain('  1. Nested item');
  });

  it('should correctly format bulleted lists', () => {
    const before: AppPartialBlock[] = [];
    const after: AppPartialBlock[] = [
      {
        id: '1',
        type: BlockType.BULLET_LIST_ITEM,
        props: {},
        content: [{ type: 'text', text: 'Bullet 1', styles: {} }],
        children: [
          {
            id: '2',
            type: BlockType.BULLET_LIST_ITEM,
            props: {},
            content: [{ type: 'text', text: 'Nested Bullet', styles: {} }],
            children: [],
          },
        ],
      },
    ];
    const { modified } = getChangedBlocks(before, after);
    expect(modified).toBe('* Bullet 1\n  * Nested Bullet');
  });

  it('should correctly format and number numbered lists', () => {
    const before: AppPartialBlock[] = [];
    const after = JSON.parse(JSON.stringify(sampleJson));
    const { modified } = getChangedBlocks(before, after);
    expect(modified).toContain('1. First item');
    expect(modified).toContain('2. Second item');
  });

  it('should reset numbered list counter when interrupted', () => {
    const before: AppPartialBlock[] = [];
    const after: AppPartialBlock[] = [
      ...sampleJson,
      {
        id: 'some-other-id',
        type: BlockType.PARAGRAPH,
        props: {},
        content: [{ type: 'text', text: 'interruption', styles: {} }],
        children: [],
      },
      {
        id: 'another-numbered-item',
        type: BlockType.NUMBERED_LIST_ITEM,
        props: {},
        content: [{ type: 'text', text: 'Third item', styles: {} }],
        children: [],
      },
    ];
    const { modified } = getChangedBlocks(before, after);
    expect(modified).toContain('2. Second item');
    expect(modified).toContain('1. Third item');
  });

  it('should handle mixed content correctly', () => {
    const before: AppPartialBlock[] = [];
    const after: AppPartialBlock[] = [
      {
        id: 'p1',
        type: BlockType.PARAGRAPH,
        props: {},
        content: [{ type: 'text', text: 'Hello', styles: {} }],
        children: [],
      },
      {
        id: 'b1',
        type: BlockType.BULLET_LIST_ITEM,
        props: {},
        content: [{ type: 'text', text: 'Bullet', styles: {} }],
        children: [],
      },
      ...sampleJson,
    ];
    const { modified } = getChangedBlocks(before, after);
    expect(modified).toContain('Hello');
    expect(modified).toContain('* Bullet');
    expect(modified).toContain('1. First item');
  });
});
