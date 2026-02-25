interface StyledContent {
  text: string;
  type: 'text';
  styles?: {
    textColor?: string;
    backgroundColor?: string;
    [key: string]: any;
  };
}

/**
 * Applies red styling to all blocks in old_block_ids to indicate they are being removed
 */
export const applyRedStylingToOldBlocks = (oldBlockIds: string[], policyBlocks: any[]) => {
  oldBlockIds.forEach((blockId) => {
    const block = policyBlocks.find((b) => b.id === blockId);
    if (block) {
      // Apply red styling to the block's content
      if (Array.isArray(block.content)) {
        block.content = block.content.map((contentItem: any) => {
          if (contentItem?.type === 'text') {
            return {
              ...contentItem,
              styles: {
                ...contentItem.styles,
                textColor: 'red',
                backgroundColor: 'red',
              },
            };
          }
          return contentItem;
        });
      }

      // Recursively apply red styling to children
      if (Array.isArray(block.children)) {
        block.children.forEach((childBlock: any) => {
          if (Array.isArray(childBlock.content)) {
            childBlock.content = childBlock.content.map((contentItem: any) => {
              if (contentItem?.type === 'text') {
                return {
                  ...contentItem,
                  styles: {
                    ...contentItem.styles,
                    textColor: 'red',
                    backgroundColor: 'red',
                  },
                };
              }
              return contentItem;
            });
          }
        });
      }
    }
  });
};
