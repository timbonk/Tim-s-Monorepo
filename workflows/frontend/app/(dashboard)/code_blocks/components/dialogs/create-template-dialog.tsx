'use client';

import { useEffect, useMemo, useState } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { SharedCodeKind } from '../../types';
import { CODE_KIND_LABELS } from '../../constants';
import { useCreateSharedCodeTemplate } from '../../page.state';
import { isSnakeCase } from '@/lib/strings/isSnakeCase';

type Props = {
  isOpen: boolean;
  onClose: () => void;
  onSuccess?: (createdId: string) => void;
};

const CreateSharedCodeTemplateDialog = ({ isOpen, onClose, onSuccess }: Props) => {
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [kind, setKind] = useState<SharedCodeKind>(SharedCodeKind.POST_CONVERSATION);

  const createMutation = useCreateSharedCodeTemplate();
  const isSubmitting = createMutation.isPending;

  const trimmedName = name.trim();
  const isNameValid = trimmedName.length > 0 && isSnakeCase(trimmedName);
  const canSubmit = useMemo(() => isNameValid && !!kind, [isNameValid, kind]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!canSubmit) return;
    try {
      const result = await createMutation.mutateAsync({
        name: name.trim(),
        description: description.trim() || undefined,
        kind,
      });
      setName('');
      setDescription('');
      setKind(SharedCodeKind.POST_CONVERSATION);
      onSuccess?.(result.id);
      onClose();
    } catch (err) {
      // handled via mutation onError
    }
  };

  useEffect(() => {
    if (!isOpen) {
      setName('');
      setDescription('');
      setKind(SharedCodeKind.POST_CONVERSATION);
    }
  }, [isOpen]);

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Create Shared Code Template</DialogTitle>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="name">Name</Label>
            <Input
              id="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., get_user_info"
              required
            />
            {trimmedName.length > 0 && (
              <p
                className={`text-xs ${isSnakeCase(trimmedName) ? 'text-green-500' : 'text-red-500'}`}
              >
                {isSnakeCase(trimmedName)
                  ? '✓ Valid snake_case name'
                  : '✕ Must be snake_case (e.g., get_user_info)'}
              </p>
            )}
          </div>

          <div className="space-y-2">
            <Label>Kind</Label>
            <Select value={kind} onValueChange={(v: SharedCodeKind) => setKind(v)}>
              <SelectTrigger className="h-11">
                <SelectValue placeholder="Select kind" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={SharedCodeKind.POST_CONVERSATION}>
                  {CODE_KIND_LABELS[SharedCodeKind.POST_CONVERSATION]}
                </SelectItem>
                <SelectItem value={SharedCodeKind.EXECUTABLE_BLOCK}>
                  {CODE_KIND_LABELS[SharedCodeKind.EXECUTABLE_BLOCK]}
                </SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-2">
            <Label htmlFor="description">Description</Label>
            <Textarea
              id="description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Optional description"
              rows={3}
            />
          </div>

          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={!canSubmit || isSubmitting}>
              Create
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
};

export default CreateSharedCodeTemplateDialog;
