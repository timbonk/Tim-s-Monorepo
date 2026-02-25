'use client';

import { useMemo, useState, useCallback } from 'react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import CodeEditor from '@/components/inputs/CodeEditor';
import { useMutation } from '@tanstack/react-query';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { toast } from 'sonner';
import { createSharedCodeVersion } from '../../actions';

type Props = {
  isOpen: boolean;
  onClose: () => void;
  templateId: string;
  onCreated?: () => void;
};

const AddVersionDialog = ({ isOpen, onClose, templateId, onCreated }: Props) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  const [code, setCode] = useState<string>('');
  const [inputSchema, setInputSchema] = useState<string>('{}');
  const [commitMessage, setCommitMessage] = useState<string>('');

  const canSubmit = useMemo(() => code.trim().length > 0, [code]);

  const createMutation = useMutation({
    mutationFn: async () => {
      if (!accessToken) throw new Error('No access token');
      let parsedSchema: any = undefined;
      if (inputSchema.trim()) {
        try {
          parsedSchema = JSON.parse(inputSchema);
        } catch (e) {
          throw new Error('Input schema must be valid JSON');
        }
      }
      return createSharedCodeVersion(accessToken, {
        template_id: templateId,
        code,
        commit_message: commitMessage || undefined,
        input_schema: parsedSchema,
      });
    },
    onSuccess: () => {
      toast.success('Draft version created');
      onCreated?.();
      setCode('');
      setInputSchema('{}');
      setCommitMessage('');
    },
    onError: (err: any) => {
      toast.error(err?.message || 'Failed to create version');
    },
  });

  const handleClose = useCallback(() => {
    if (!createMutation.isPending) onClose();
  }, [createMutation.isPending, onClose]);

  return (
    <Dialog open={isOpen} onOpenChange={handleClose}>
      <DialogContent className="max-w-5xl w-[96vw]">
        <DialogHeader>
          <DialogTitle>Add Version</DialogTitle>
        </DialogHeader>
        <div className="grid grid-cols-2 gap-4 min-h-[420px]">
          <div className="flex flex-col min-h-0">
            <Label className="mb-2">Code</Label>
            <div className="flex-1 min-h-0 h-[360px]">
              <CodeEditor
                value={code}
                onChange={setCode}
                language="python"
                placeholder="Enter your Python code here..."
                disabled={createMutation.isPending}
              />
            </div>
          </div>
          <div className="flex flex-col min-h-0">
            <Label className="mb-2">Input schema (JSON)</Label>
            <div className="flex-1 min-h-0 h-[360px]">
              <CodeEditor
                value={inputSchema}
                onChange={setInputSchema}
                language="json-schema"
                placeholder="{ }"
                disabled={createMutation.isPending}
              />
            </div>
            <div className="mt-4">
              <Label className="mb-1" htmlFor="commit">
                Commit message (optional)
              </Label>
              <Input
                id="commit"
                value={commitMessage}
                onChange={(e) => setCommitMessage(e.target.value)}
                placeholder="Describe your changes"
                disabled={createMutation.isPending}
              />
            </div>
          </div>
        </div>
        <DialogFooter className="mt-4">
          <Button variant="outline" onClick={handleClose} disabled={createMutation.isPending}>
            Cancel
          </Button>
          <Button
            onClick={() => createMutation.mutate()}
            disabled={!canSubmit || createMutation.isPending}
          >
            {createMutation.isPending ? 'Creating...' : 'Create Draft'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default AddVersionDialog;
