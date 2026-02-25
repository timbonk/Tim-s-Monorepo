// Helper function to insert block at the correct position
export const insertBlockInPolicy = (policyBlocks: any[], newBlock: any, oldBlockIds?: string[]) => {
  if (!oldBlockIds || oldBlockIds.length === 0) {
    // No old block IDs, insert at the top
    policyBlocks.unshift(newBlock);
  } else {
    // Find the last old block ID and insert after it
    const lastOldBlockId = oldBlockIds[oldBlockIds.length - 1];
    const lastOldBlockIndex = policyBlocks.findIndex((block) => block.id === lastOldBlockId);

    if (lastOldBlockIndex >= 0) {
      policyBlocks.splice(lastOldBlockIndex + 1, 0, newBlock);
    } else {
      // If old block not found, insert at the end
      policyBlocks.push(newBlock);
    }
  }
};
