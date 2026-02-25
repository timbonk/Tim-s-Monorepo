// Ensure a minimum number of blocks (rows)
export const ensureMinimumBlocks = (blocks: any[], minRows: number = 5) => {
  if (!blocks || !Array.isArray(blocks)) {
    blocks = [];
  }

  const currentLength = blocks.length;

  if (currentLength < minRows) {
    // Add empty paragraph blocks until we reach the minimum
    for (let i = currentLength; i < minRows; i++) {
      blocks.push({
        type: 'paragraph' as const,
        content: '',
      });
    }
  }

  return blocks;
};
