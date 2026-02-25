import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { SaveIcon, Upload } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { StatusCell } from '@/app/(dashboard)/knowledge/shared/table-cells/status-cell';
import { TicketStatus } from '@/app/(dashboard)/tickets/types';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { LLMAction, LLMActionTemplate, LLMActionVersion } from '../../../types';

export interface ActionsDetailHeaderProps {
  selectedAction: LLMAction | null;
  setSelectedAction: React.Dispatch<React.SetStateAction<LLMAction | null>>;
  setTestResult: (result: any) => void;
  testValues: string;
  setTestLoading: (testLoading: boolean) => void;
  onSaveDraft: () => Promise<boolean>;
  onPublish: () => Promise<void>;
  template: LLMActionTemplate | null;
  versions?: LLMActionVersion[] | null;
  isDraftView?: boolean;
}

export const ActionsDetailHeader = ({
  selectedAction,
  setSelectedAction,
  setTestResult,
  testValues,
  setTestLoading,
  onSaveDraft,
  onPublish,
  template,
  versions,
  isDraftView = true,
}: ActionsDetailHeaderProps) => {
  const isMember = useIsMemberRole();
  const [isDisplayUnsavedChangesDialog, setIsDisplayUnsavedChangesDialog] = useState(false);
  const router = useRouter();
  const [saving, setSaving] = useState(false);
  const [publishing, setPublishing] = useState(false);

  const status = template && template.versions_count > 0 ? 'LIVE' : 'DRAFT';

  // Detect if local state diverges from what was loaded from the template/draft
  const isDirty = (() => {
    if (!selectedAction || !template) return false;
    const draft = template.draft;
    if (selectedAction.name !== template.name) return true;
    if (selectedAction.description !== template.description) return true;
    if (draft) {
      if (selectedAction.method !== draft.method) return true;
      if (selectedAction.url !== draft.url) return true;
      if (JSON.stringify(selectedAction.headers) !== JSON.stringify(draft.headers)) return true;
      if (JSON.stringify(selectedAction.input_schema) !== JSON.stringify(draft.input_schema))
        return true;
    }
    return false;
  })();

  const handleBack = () => {
    if (isDirty) setIsDisplayUnsavedChangesDialog(true);
    else router.push('/actions');
  };

  const handleSaveDraft = async () => {
    setSaving(true);
    try {
      await onSaveDraft();
    } finally {
      setSaving(false);
    }
  };

  const handlePublish = async () => {
    setPublishing(true);
    try {
      await onPublish();
    } finally {
      setPublishing(false);
    }
  };

  return (
    <div>
      <div className="flex justify-between items-center">
        <div className="flex items-center gap-4">
          <Button onClick={handleBack} size="sm" variant="outline">
            Go back
          </Button>
        </div>
        <div className="flex items-center gap-2 -mr-2">
          <Button
            size="sm"
            variant="outline"
            onClick={handleSaveDraft}
            disabled={saving || publishing || isMember || !isDraftView}
          >
            <SaveIcon className="w-4 h-4 mr-2" />
            {saving ? 'Saving...' : 'Save Draft'}
          </Button>
          <Button
            size="sm"
            onClick={handlePublish}
            disabled={saving || publishing || isMember || !isDraftView}
          >
            <Upload className="w-4 h-4 mr-2" />
            {publishing ? 'Publishing...' : 'Publish'}
          </Button>
          <StatusCell
            status={status as TicketStatus}
            className="h-8 min-w-[74px] justify-center pr-3"
          />
        </div>
      </div>
      <Dialog open={isDisplayUnsavedChangesDialog} onOpenChange={setIsDisplayUnsavedChangesDialog}>
        <DialogContent className="sm:max-w-[425px]">
          <DialogHeader>
            <DialogTitle>Unsaved changes</DialogTitle>
            <DialogDescription>
              Are you sure you want to go back without saving your changes? Any unsaved progress
              will be lost.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="mt-4">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setIsDisplayUnsavedChangesDialog(false)}
            >
              Cancel
            </Button>
            <Button
              variant="destructive"
              size="sm"
              onClick={() => {
                setIsDisplayUnsavedChangesDialog(false);
                router.push('/actions');
              }}
            >
              Go back
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
