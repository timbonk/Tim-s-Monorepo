'use client';

import { createKnowledgeBase } from '../../../actions';
import { KnowledgeBase } from '../../../types';
import { RootState } from '@/app/state';
import { setKnowledgeBases } from '@/app/state/knowledgeBaseSlice';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { useAtomValue } from 'jotai';
import { Copy, AlertCircle } from 'lucide-react';
import { useState, useEffect } from 'react';
import { useDispatch, useSelector } from 'react-redux';

interface DuplicateConfirmationDialogProps {
  isOpen: boolean;
  onClose: () => void;
  kb: KnowledgeBase;
}

export const DuplicateConfirmationDialog = ({
  isOpen,
  onClose,
  kb,
}: DuplicateConfirmationDialogProps) => {
  const dispatch = useDispatch();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [name, setName] = useState(`${kb.name} (Copy)`);
  const [description, setDescription] = useState(kb.description);
  const [isDuplicating, setIsDuplicating] = useState(false);
  const [errors, setErrors] = useState<{ name?: string; description?: string }>({});

  const knowledgeBases = useSelector((state: RootState) => state.knowledge_base.knowledge_bases);

  useEffect(() => {
    if (isOpen) {
      setName(`${kb.name} (Copy)`);
      setDescription(kb.description);
      setErrors({});
    }
  }, [isOpen, kb]);

  function validateInputs() {
    const newErrors: { name?: string; description?: string } = {};
    if (!name || name.trim().length < 2) {
      newErrors.name = 'Name must be at least 2 characters long';
    }
    if (description && description.trim().length < 2) {
      newErrors.description = 'Description must be at least 2 characters long';
    }
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  }

  async function handleDuplicate() {
    const newKnowledgeBaseData: Partial<KnowledgeBase> = {
      name: name,
      description: description,
    };
    // Call the API to duplicate the knowledge base
    const newKnowledgeBase = await createKnowledgeBase(accessToken as string, newKnowledgeBaseData);
    // Update the state
    dispatch(
      setKnowledgeBases({
        knowledgeBases: [...knowledgeBases, newKnowledgeBase],
      }),
    );
  }

  const handleConfirm = async () => {
    if (!validateInputs()) return;

    setIsDuplicating(true);
    try {
      await handleDuplicate();
      onClose();
    } catch (error) {
      console.error('Failed to duplicate:', error);
      setErrors({ name: 'Failed to duplicate. Please try again.' });
    } finally {
      setIsDuplicating(false);
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="min-w-[425px] sm:min-w-[625px]">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Copy className="h-5 w-5" />
            Duplicate Knowledge Base
          </DialogTitle>
          <DialogDescription>
            Create a copy of the knowledge base with a new name and description.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-4 py-4">
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="name" className="text-right">
              Name
            </Label>
            <Input
              id="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="col-span-3"
            />
          </div>
          {errors.name && (
            <p className="text-sm text-destructive col-start-2 col-span-3">{errors.name}</p>
          )}
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="description" className="text-right">
              Description
            </Label>
            <Textarea
              id="description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="col-span-3 min-h-[150px]"
            />
          </div>
          {errors.description && (
            <p className="text-sm text-destructive col-start-2 col-span-3">{errors.description}</p>
          )}
        </div>
        {Object.keys(errors).length > 0 && (
          <Alert variant="destructive">
            <AlertCircle className="h-4 w-4" />
            <AlertDescription>Please correct the errors above before duplicating.</AlertDescription>
          </Alert>
        )}
        <DialogFooter>
          <Button variant="outline" onClick={onClose} disabled={isDuplicating}>
            Cancel
          </Button>
          <Button onClick={handleConfirm} disabled={isDuplicating}>
            {isDuplicating ? 'Duplicating...' : 'Duplicate'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
