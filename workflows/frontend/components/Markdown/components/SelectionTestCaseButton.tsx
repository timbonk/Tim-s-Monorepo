'use client';

import React, { useState, useEffect } from 'react';
import { TestTube, Loader2 } from 'lucide-react';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { useAtomValue } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { generateTestCases } from '@/app/(dashboard)/agents/actions';
import { TestCase } from '@/app/(dashboard)/agents/types';
import { toast } from 'sonner';
import type { AppBlockNoteEditor } from '@/lib/blocknote/schema';
import type { BlockNote } from '@/app/(dashboard)/agents/types';

const TEST_CASES_GENERATED_FROM_SELECTION_EVENT = 'testCasesGeneratedFromSelection';

interface SelectionTestCaseButtonProps {
  editor: AppBlockNoteEditor;
  onGenerated?: (testCases: TestCase[]) => void;
  onError?: (error: Error) => void;
}

export const SelectionTestCaseButton = ({
  editor,
  onGenerated,
  onError,
}: SelectionTestCaseButtonProps) => {
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [isLoading, setIsLoading] = useState(false);
  const [hasSelection, setHasSelection] = useState(false);

  // Effect to check selection state using native selectionchange event
  useEffect(() => {
    if (!editor) return;

    const checkSelection = () => {
      try {
        const selection = editor.getSelection();
        const hasValidSelection = (selection?.blocks?.length ?? 0) > 0;
        setHasSelection(hasValidSelection);
      } catch {
        setHasSelection(false);
      }
    };

    // Initial check
    checkSelection();

    // Listen for selection changes using native event
    const handleSelectionChange = () => {
      checkSelection();
    };

    document.addEventListener('selectionchange', handleSelectionChange);

    return () => {
      document.removeEventListener('selectionchange', handleSelectionChange);
    };
  }, [editor]);

  const handleGenerate = async () => {
    if (isLoading || !editor) return;

    try {
      // Get the current selection
      const selection = editor.getSelection();
      if (!selection || !selection.blocks || selection.blocks.length === 0) {
        toast.error('Please select some text to generate test cases from.');
        return;
      }

      // Create a BlockNote object from selected content
      const blockNote: BlockNote = {
        name: 'Selected Text',
        blocks: selection.blocks,
        has_diff_changes: false,
      };

      if (!accessToken) {
        toast.error('Missing auth token');
        return;
      }

      setIsLoading(true);
      toast.info('Generating test cases from selection...', {
        description: 'This may take a moment. Test cases will be displayed once ready.',
      });

      const testCases: TestCase[] = await generateTestCases(
        accessToken,
        blockNote,
        selectedAgent?.id,
      );

      // Emit a custom event that the agent header can listen for
      // This allows us to reuse the existing test case modal
      window.dispatchEvent(
        new CustomEvent(TEST_CASES_GENERATED_FROM_SELECTION_EVENT, {
          detail: { testCases },
        }),
      );

      if (onGenerated) {
        onGenerated(testCases);
      }
    } catch (err: any) {
      console.error('Failed to generate test cases from selection', err);
      const error = err instanceof Error ? err : new Error('Failed to generate test cases');

      if (onError) {
        onError(error);
      } else {
        toast.error(err?.message || 'Failed to generate test cases');
      }
    } finally {
      setIsLoading(false);
    }
  };

  // Don't render if no selection
  if (!hasSelection) {
    return null;
  }

  return (
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger asChild>
          <button
            onClick={handleGenerate}
            disabled={isLoading}
            className="flex items-center justify-center px-2 rounded hover:bg-neutral-900 transition-colors disabled:opacity-50"
            type="button"
          >
            {isLoading ? (
              <Loader2 className="w-4 h-4 animate-spin text-secondary" />
            ) : (
              <TestTube className="w-4 h-4 text-secondary" />
            )}
          </button>
        </TooltipTrigger>
        <TooltipContent side="top">
          {isLoading ? 'Generating…' : 'Generate test cases from selection'}
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
};

export { TEST_CASES_GENERATED_FROM_SELECTION_EVENT };
