export const goToBlockById = (blockId: string) => {
  if (!blockId) return;

  const blockEl = document.querySelector(`.bn-block[data-id="${blockId}"]`);
  if (blockEl) {
    blockEl.scrollIntoView({ behavior: 'smooth', block: 'start' });

    // Optional visual highlight
    blockEl.classList.add('blocknote-highlight');
    setTimeout(() => {
      blockEl.classList.remove('blocknote-highlight');
    }, 1500);

    // Select all text in the block
    const range = document.createRange();
    const selection = window.getSelection();

    try {
      // Select the entire contents of the block
      range.selectNodeContents(blockEl);
      selection?.removeAllRanges();
      selection?.addRange(range);
    } catch (error) {
      console.error('Error selecting text:', error);
    }
  }
};
