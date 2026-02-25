import { useEffect } from 'react';
import { toast } from 'sonner';

/**
 * Hook to filter out tables and blockquotes from pasted content in BlockNote editor
 * @param editor - BlockNote editor instance
 * @param disabled - Whether the editor is disabled
 */
export const usePasteFilter = (editor: any, disabled: boolean = false) => {
  useEffect((): void | (() => void) => {
    if (!editor) return;

    const handlePaste = (event: Event) => {
      if (disabled) return;

      const clipboardEvent = event as ClipboardEvent;
      const clipboardData = clipboardEvent.clipboardData || (window as any).clipboardData;
      if (!clipboardData) return;

      const pastedText = clipboardData.getData('text/plain');
      if (!pastedText) return;

      // Check for table syntax (lines with pipes and dashes)
      const containsTable = /\|.*\|/.test(pastedText) && /-{2,}/.test(pastedText);

      // Check for blockquote syntax (lines starting with >)
      const containsBlockquote = /^>\s*/m.test(pastedText);

      if (containsTable || containsBlockquote) {
        event.preventDefault();
        event.stopPropagation();
        toast.error('Pasting tables and blockquotes is not allowed.');
        return;
      }
    };

    // Get the editor container element
    const editorContainer = document.querySelector('.blocknote-custom-styles');
    if (editorContainer) {
      editorContainer.addEventListener('paste', handlePaste, true);

      return () => {
        editorContainer.removeEventListener('paste', handlePaste, true);
      };
    }
  }, [editor, disabled]);
};
