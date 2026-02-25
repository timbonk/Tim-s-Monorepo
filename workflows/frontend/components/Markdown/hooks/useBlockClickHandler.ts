import { useEffect, useRef } from 'react';

/**
 * Hook to enhance cursor behavior in BlockNote:
 * - Clicking far to the right of a block places the cursor at the end
 * - Preserves text selection, shift+click, and drag behavior
 *
 * @param containerRef - Ref to the BlockNote container
 * @param editor - BlockNote editor instance
 */
export const useBlockClickHandler = (containerRef: HTMLDivElement | null, editor: any) => {
  const isSelecting = useRef(false);
  const shouldMoveCursorToEnd = useRef<string | null>(null);

  useEffect(() => {
    if (!containerRef || !editor) return;

    const handleMouseDown = (e: MouseEvent) => {
      if (!editor?.document) return;

      isSelecting.current = false;
      shouldMoveCursorToEnd.current = null;

      if (e.shiftKey || e.buttons !== 1) {
        isSelecting.current = true;
        return;
      }

      const target = e.target as HTMLElement;
      const selection = window.getSelection();
      if (selection && selection.toString().length > 0) {
        isSelecting.current = true;
        return;
      }

      if (
        !target.classList ||
        !(
          target.classList.contains('bn-block-content-wrapper') ||
          target.classList.contains('bn-block-content')
        )
      ) {
        return;
      }

      const blockEl = target.closest('.bn-block');
      if (!blockEl) return;

      const blockId = blockEl.getAttribute('data-id');
      if (!blockId) return;

      const rect = target.getBoundingClientRect();
      const contentWidth = Array.from(target.childNodes).reduce((width, node) => {
        if (node.nodeType === Node.TEXT_NODE) {
          const range = document.createRange();
          range.selectNodeContents(node);
          return Math.max(width, range.getBoundingClientRect().width);
        }
        if (node instanceof HTMLElement) {
          return Math.max(width, node.offsetWidth);
        }
        return width;
      }, 0);

      const clickedFarRight = e.clientX - rect.left > contentWidth + 10;
      if (clickedFarRight) {
        shouldMoveCursorToEnd.current = blockId;
      }
    };

    const handleMouseUp = () => {
      const selection = window.getSelection();
      if (selection && selection.toString().length > 0) {
        shouldMoveCursorToEnd.current = null;
        return;
      }

      const blockId = shouldMoveCursorToEnd.current;
      if (!blockId) return;

      const block = editor.document.find((b: any) => b.id === blockId);
      if (block) {
        requestAnimationFrame(() => {
          editor.focus();
          editor.setTextCursorPosition(block, 'end');
          shouldMoveCursorToEnd.current = null;
        });
      }
    };

    const handleMouseMove = (e: MouseEvent) => {
      if (e.buttons === 1) {
        isSelecting.current = true;
      }
    };

    containerRef.addEventListener('mousedown', handleMouseDown, true);
    containerRef.addEventListener('mouseup', handleMouseUp, true);
    containerRef.addEventListener('mousemove', handleMouseMove, true);

    return () => {
      containerRef.removeEventListener('mousedown', handleMouseDown, true);
      containerRef.removeEventListener('mouseup', handleMouseUp, true);
      containerRef.removeEventListener('mousemove', handleMouseMove, true);
    };
  }, [containerRef, editor]);
};
