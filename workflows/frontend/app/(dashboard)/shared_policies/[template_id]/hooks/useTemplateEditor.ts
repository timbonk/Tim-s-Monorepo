import { useState, useRef, useEffect, useCallback } from 'react';
import type { SharedPolicyTemplate, BlockNotePayload } from '../../types';
import { useUpdateTemplate, usePublishTemplate } from '../../page.state';
import { SHARED_POLICY_MESSAGES } from '../../constants';
import { toast } from 'sonner';

interface UseTemplateEditorParams {
  template: SharedPolicyTemplate | undefined;
  templateId: string;
  isDraftView: boolean;
  onPublishSuccess?: (versionId: string) => void;
}

export const useTemplateEditor = ({
  template,
  templateId,
  isDraftView,
  onPublishSuccess,
}: UseTemplateEditorParams) => {
  const updateTemplate = useUpdateTemplate();
  const publishTemplate = usePublishTemplate();

  const [editorBlocks, setEditorBlocks] = useState<BlockNotePayload['blocks']>([]);
  const draftEditsRef = useRef<BlockNotePayload['blocks'] | null>(null);
  const [hasUnsavedEdits, setHasUnsavedEdits] = useState(false);
  const [editorKey, setEditorKey] = useState<string>(`draft-${templateId}`);
  const prevTemplateIdRef = useRef<string | null>(null);

  // Initialize editor blocks when template changes (only on template ID change)
  useEffect(() => {
    const currentTemplateId = template?.id;
    const templateIdChanged = currentTemplateId !== prevTemplateIdRef.current;

    if (template?.blocks_draft?.blocks && templateIdChanged) {
      // Template ID actually changed - reset to new template's draft
      setEditorBlocks(template.blocks_draft.blocks);
      draftEditsRef.current = template.blocks_draft.blocks;
      setEditorKey(`draft-${template.id}`);
      setHasUnsavedEdits(false);
      prevTemplateIdRef.current = currentTemplateId || null;
    }
  }, [template?.id, template?.blocks_draft?.blocks]);

  // Sync editorBlocks from draftEditsRef when switching back to draft view
  useEffect(() => {
    if (isDraftView && draftEditsRef.current) {
      setEditorBlocks(draftEditsRef.current);
    }
  }, [isDraftView]);

  // Handle editor changes
  const handleEditorChange = useCallback(
    (blocks: BlockNotePayload['blocks']) => {
      draftEditsRef.current = blocks;
      if (!hasUnsavedEdits) {
        setHasUnsavedEdits(true);
      }
    },
    [hasUnsavedEdits],
  );

  // Handle save draft
  const handleSaveDraft = useCallback(async () => {
    if (!template) return;

    try {
      const blocksToSave = draftEditsRef.current || editorBlocks;
      await updateTemplate.mutateAsync({
        templateId: template.id,
        payload: {
          blocks_draft: {
            name: template.name,
            blocks: blocksToSave,
          },
        },
      });
      setHasUnsavedEdits(false);
      toast.success(SHARED_POLICY_MESSAGES.SAVE_SUCCESS);
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Failed to save draft';
      toast.error(message);
    }
  }, [template, updateTemplate, editorBlocks]);

  // Handle publish
  const handlePublish = useCallback(async () => {
    if (!template) return;

    try {
      const blocksToSave = draftEditsRef.current || editorBlocks;
      // First save draft
      await updateTemplate.mutateAsync({
        templateId: template.id,
        payload: {
          blocks_draft: {
            name: template.name,
            blocks: blocksToSave,
          },
        },
      });

      // Then publish
      const newVersion = await publishTemplate.mutateAsync(template.id);
      if (newVersion?.id && onPublishSuccess) {
        onPublishSuccess(newVersion.id);
      }

      setHasUnsavedEdits(false);
      toast.success(SHARED_POLICY_MESSAGES.PUBLISH_SUCCESS);
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Failed to publish version';
      toast.error(message);
    }
  }, [template, updateTemplate, publishTemplate, editorBlocks, onPublishSuccess]);

  return {
    editorBlocks,
    hasUnsavedEdits,
    editorKey,
    handleEditorChange,
    handleSaveDraft,
    handlePublish,
    isSaving: updateTemplate.isPending,
    isPublishing: publishTemplate.isPending,
  };
};
