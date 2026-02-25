export const extractTextFromBlock = (block: any): string => {
  if (!block) return '';

  // If the block has content array, extract text from it
  if (Array.isArray(block.content)) {
    return block.content
      .map((item: any) => {
        if (typeof item === 'string') return item;
        if (item && typeof item === 'object') {
          // Handle text objects
          if (item.type === 'text' && item.text) return item.text;

          // Handle action objects
          if (item.type === 'action' && item.props?.actionName) {
            return `[${item.props.actionName}]`;
          }

          // Handle mention objects
          if (item.type === 'mention' && item.props?.mention) {
            return `@${item.props.mention}`;
          }

          // Handle other content types
          if (item.text) return item.text;
        }
        return '';
      })
      .join('')
      .trim();
  }

  // If the block has text property directly
  if (block.text) return block.text;

  // If the block has content property as string
  if (typeof block.content === 'string') return block.content;

  return '';
};
