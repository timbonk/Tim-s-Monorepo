/**
 * Removes old blocks from policy blocks array based on their IDs
 * Removes blocks in reverse order to avoid index shifting issues
 */
export const removeOldBlocks = (oldBlockIds: string[], policyBlocks: any[]) => {
  if (!oldBlockIds || oldBlockIds.length === 0) return;

  // Remove blocks in reverse order to avoid index shifting issues
  const blocksToRemove = oldBlockIds
    .map((id) => policyBlocks.findIndex((block) => block.id === id))
    .filter((index) => index !== -1)
    .sort((a, b) => b - a); // Sort in descending order

  blocksToRemove.forEach((index) => {
    policyBlocks.splice(index, 1);
  });
};
