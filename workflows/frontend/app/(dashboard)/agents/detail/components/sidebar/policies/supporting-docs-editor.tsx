'use client';

import { useState, useEffect, useCallback } from 'react';
import { Button } from '@/components/ui/button';
import { useAtom } from 'jotai';
import { activeFileAtom, selectedAgentAtom } from '@/jotai/agents';
import { toast } from 'sonner';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from '@/components/ui/dialog';
import { getVariableStoreKeys } from '@/lib/blocknote/schema';
import type { BlockNote } from '@/app/(dashboard)/agents/types';
import { MarkdownEditor } from '@/components/Markdown/DynamicEditor';
import { getAvailableActions } from '@/app/(dashboard)/agents/utils/getAvailableActions';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

const SupportingDocsEditor = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const [activeFile, setActiveFile] = useAtom(activeFileAtom);
  const [supportingDoc, setSupportingDocDocument] = useState<BlockNote | null>(null);
  const [showDeleteDialog, setShowDeleteDialog] = useState(false);
  const [localContent, setLocalContent] = useState<any>(null);

  // Handle content changes with debouncing
  const handleContentChange = useCallback(
    (content: any) => {
      // Fix the TypeScript error by adding a null check for supportingDoc
      if (!supportingDoc) {
        console.error('No supporting docs document selected');
        return;
      }

      // Use requestAnimationFrame to defer state updates and avoid flushSync warnings
      requestAnimationFrame(() => {
        // Update the agent with proper immutability
        setSelectedAgent((prev: any) => {
          if (!prev || !prev.policies || !prev.policies.supporting_docs) return prev;

          // Create updated supportingDocs array with null check for supportingDoc
          const updatedSupportingDocDocuments = prev.policies.supporting_docs.map((s: any) => {
            // This is where the TypeScript error was occurring - supportingDoc was possibly null
            if (s.name === supportingDoc.name) {
              return {
                ...s,
                blocks: content,
              };
            }
            return s;
          });

          // Return new agent state with updated supportingDocs in the correct path
          return {
            ...prev,
            policies: {
              ...prev.policies,
              supporting_docs: updatedSupportingDocDocuments,
            },
          };
        });
      });
    },
    [supportingDoc, setSelectedAgent],
  );

  // Keep supporting docs editor in sync when switching files or when Atlas modifies blocks
  useEffect(() => {
    if (!selectedAgent?.policies?.supporting_docs) return;

    const typedSupportingDocDocuments = selectedAgent?.policies?.supporting_docs as BlockNote[];

    if (activeFile.folder === 'policies/supporting_docs') {
      let currentSupportingDocDocument = typedSupportingDocDocuments.find(
        (s) => s.name === activeFile.file,
      );

      if (!currentSupportingDocDocument) {
        currentSupportingDocDocument = typedSupportingDocDocuments.find(
          (s) => s.name.toLowerCase() === activeFile.file.toLowerCase(),
        );
      }

      if (currentSupportingDocDocument) {
        // Update when:
        // - switching to a different document, OR
        // - the underlying blocks changed (e.g. from Atlas str_replace), OR
        // - we have no local content yet
        const isSameDoc = supportingDoc?.name === currentSupportingDocDocument.name;
        const hasBlockChanges =
          isSameDoc && (supportingDoc as any)?.blocks !== currentSupportingDocDocument.blocks;

        if (!isSameDoc || hasBlockChanges || !localContent) {
          // Use requestAnimationFrame to defer state updates and avoid flushSync warnings
          requestAnimationFrame(() => {
            setSupportingDocDocument(currentSupportingDocDocument);
            setLocalContent(currentSupportingDocDocument.blocks);
          });
        }
      }
    }
  }, [
    selectedAgent?.policies?.supporting_docs,
    activeFile.folder,
    activeFile.file,
    supportingDoc?.name,
  ]);

  const handleDeleteSupportingDocDocument = () => {
    if (!supportingDoc || !selectedAgent?.policies?.supporting_docs) return;

    // Remove the supporting docs documnet
    const updatedSupportingDocDocuments = selectedAgent.policies?.supporting_docs.filter(
      (s: BlockNote) => s.name !== supportingDoc.name,
    );

    // Update the agent with the correct path to supportingDocs
    setSelectedAgent((prev: any) => {
      if (!prev) return prev;
      return {
        ...prev,
        policies: {
          ...prev.policies,
          supporting_docs: updatedSupportingDocDocuments,
        },
      };
    });

    // Navigate to another supportingDoc or the first file
    if (updatedSupportingDocDocuments.length > 0) {
      const firstsupportingDoc = updatedSupportingDocDocuments[0] as BlockNote;
      setActiveFile({
        folder: 'policies/supporting_docs',
        file: firstsupportingDoc.name,
        section: '',
      });
    } else {
      // Navigate to the first file in the first folder if no supportingDocs left
      setActiveFile({ folder: 'policies', file: 'rules', section: '' });
    }

    setShowDeleteDialog(false);
    toast.success(`Document "${supportingDoc.name}" deleted`);
  };

  if (!supportingDoc) {
    return (
      <div className="p-4">
        <p>No document selected. Please select a document from the sidebar.</p>
      </div>
    );
  }

  return (
    <div className="w-full h-full flex flex-col">
      <div className="h-full rounded-lg border overflow-auto">
        <MarkdownEditor
          key={supportingDoc.name}
          value={localContent}
          onChange={handleContentChange}
          minHeight="calc(100vh - 76px)"
          headerHeight={100}
          mentionsList={getVariableStoreKeys(selectedAgent)}
          availableActions={getAvailableActions(selectedAgent)}
          disabled={
            isAgentDisabled ||
            (selectedAgent?.policies?.diffs?.some(
              (diff) =>
                diff.folder === 'policies/supporting_docs' && diff.file === supportingDoc.name,
            ) ??
              false)
          }
        />
      </div>

      {/* Delete Confirmation Dialog */}
      <Dialog open={showDeleteDialog} onOpenChange={setShowDeleteDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete document</DialogTitle>
            <DialogDescription>
              Are you sure you want to delete the document "
              {stringToSentenceCase(supportingDoc.name)}"? This action cannot be undone.
            </DialogDescription>
          </DialogHeader>
          <div className="flex justify-end space-x-2 pt-4">
            <Button
              variant="outline"
              onClick={() => setShowDeleteDialog(false)}
              disabled={isAgentDisabled}
            >
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={handleDeleteSupportingDocDocument}
              disabled={isAgentDisabled}
            >
              Delete
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default SupportingDocsEditor;
