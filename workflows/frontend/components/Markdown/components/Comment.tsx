/**
 * Comment Block Helper Functions
 *
 * The CommentBlock spec is defined in lib/blocknote/specs.tsx.
 * This file contains helper functions that need the typed editor.
 */

import type { AppBlockNoteEditor } from '@/lib/blocknote/schema';

/**
 * Sets up keyboard navigation for comment blocks.
 * Call this after the editor is initialized.
 */
export const setupCommentNavigation = (editor: AppBlockNoteEditor) => {
  if (!editor || !editor.domElement) return;

  const handleKeyDown = (event: KeyboardEvent) => {
    const position = editor.getTextCursorPosition();
    if (!position || !position.block) return;

    if (position.block.type !== 'comment') return;

    // Handle Enter key to create a new comment block
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      event.stopPropagation();

      editor.insertBlocks(
        [
          {
            type: 'comment',
            content: '',
          },
        ],
        position.block,
        'after',
      );

      setTimeout(() => {
        const blocks = editor.document;
        const blockIndex = blocks.findIndex((b) => b.id === position.block.id);

        if (blockIndex !== -1 && blockIndex + 1 < blocks.length) {
          const newBlock = blocks[blockIndex + 1];
          editor.setTextCursorPosition(newBlock, 'start');
        }
      }, 10);

      return;
    }

    // Handle Up arrow key
    if (event.key === 'ArrowUp') {
      const blocks = editor.document;
      const currentIndex = blocks.findIndex((b) => b.id === position.block.id);

      if (currentIndex > 0) {
        const prevBlock = blocks[currentIndex - 1];
        event.preventDefault();
        event.stopPropagation();
        editor.setTextCursorPosition(prevBlock, 'end');
      }
    }

    // Handle Down arrow key
    if (event.key === 'ArrowDown') {
      const blocks = editor.document;
      const currentIndex = blocks.findIndex((b) => b.id === position.block.id);

      if (currentIndex < blocks.length - 1) {
        const nextBlock = blocks[currentIndex + 1];
        event.preventDefault();
        event.stopPropagation();
        editor.setTextCursorPosition(nextBlock, 'start');
      }
    }
  };

  const domElement = editor.domElement;
  if (!domElement) return;

  domElement.removeEventListener('keydown', handleKeyDown, true);
  domElement.addEventListener('keydown', handleKeyDown, true);

  return () => {
    domElement.removeEventListener('keydown', handleKeyDown, true);
  };
};

/**
 * Creates a slash menu item for inserting comment blocks.
 */
export const getCommentSlashMenuItem = (editor: AppBlockNoteEditor) => ({
  key: 'paragraph' as const,
  title: 'Comment',
  onItemClick: () => {
    const currentBlock = editor.getTextCursorPosition().block;

    editor.updateBlock(currentBlock, {
      type: 'comment',
      content: '',
    });

    setTimeout(() => {
      editor.setTextCursorPosition(currentBlock, 'start');
    }, 0);
  },
});
