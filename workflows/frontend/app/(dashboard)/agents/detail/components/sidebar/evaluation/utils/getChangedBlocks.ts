import { extractTextFromBlock } from './extractTextFromBlock';
import { BlockType, type AppPartialBlock } from '@/lib/blocknote/schema';

const INDENTATION_SIZE = '  ';

// Support recursively parsing the children of blocks
const processBlock = (
  block: AppPartialBlock,
  indentationLevel: number,
  listIndex: number,
): string => {
  const indentation = INDENTATION_SIZE.repeat(indentationLevel);
  let prefix = '';
  if (block.type === BlockType.NUMBERED_LIST_ITEM) {
    prefix = `${listIndex}. `;
  } else if (block.type === BlockType.BULLET_LIST_ITEM) {
    prefix = '* ';
  }
  const content = indentation + prefix + extractTextFromBlock(block);
  if (block.children && block.children.length > 0) {
    let numberedListCounter = 0;
    return (
      content +
      '\n' +
      (block.children as AppPartialBlock[])
        .map((child) => {
          if (child.type === BlockType.NUMBERED_LIST_ITEM) {
            numberedListCounter++;
          } else {
            numberedListCounter = 0;
          }
          return processBlock(child, indentationLevel + 1, numberedListCounter);
        })
        .join('\n')
    );
  }
  return content;
};

export const getChangedBlocks = (
  originalBlocks: AppPartialBlock[],
  modifiedBlocks: AppPartialBlock[],
): { original: string; modified: string } => {
  if (!Array.isArray(originalBlocks) || !Array.isArray(modifiedBlocks)) {
    return { original: '', modified: '' };
  }

  const processBlocks = (blocks: AppPartialBlock[]) => {
    let numberedListCounter = 0;
    return blocks
      .map((block) => {
        if (block.type === BlockType.NUMBERED_LIST_ITEM) {
          numberedListCounter++;
        } else {
          numberedListCounter = 0;
        }
        return processBlock(block, 0, numberedListCounter);
      })
      .join('\n');
  };

  return {
    original: processBlocks(originalBlocks),
    modified: processBlocks(modifiedBlocks),
  };
};
