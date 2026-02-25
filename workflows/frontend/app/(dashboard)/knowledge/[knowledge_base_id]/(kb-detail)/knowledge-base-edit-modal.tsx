'use client';

import { KnowledgeBase } from '../../types';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { cn } from '@/lib/utils';
import { Pencil, AlertCircle, Edit } from 'lucide-react';
import { useState, useEffect } from 'react';
import { toast } from 'sonner';

interface EditKnowledgeBaseModalProps {
  kb: KnowledgeBase;
  onSave: (updatedKb: KnowledgeBase) => Promise<void>;
}

export const EditKnowledgeBaseModal = ({ kb, onSave }: EditKnowledgeBaseModalProps) => {
  const [isOpen, setIsOpen] = useState(false);
  const [name, setName] = useState(kb.name);
  const [description, setDescription] = useState(kb.description);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errors, setErrors] = useState<{ name?: string; description?: string }>({});
  const isMember = useIsMemberRole();

  useEffect(() => {
    if (isOpen) {
      setName(kb.name);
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

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!validateInputs()) return;

    setIsSubmitting(true);
    try {
      const updatedKb: KnowledgeBase = {
        ...kb,
        name: name.trim(),
        ...(description ? { description: description.trim() } : {}),
      };
      await onSave(updatedKb);
      setIsOpen(false);
      toast.success('Knowledge base updated successfully');
    } catch (error) {
      console.error('Error updating knowledge base:', error);
      toast.error('Failed to update knowledge base');
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={setIsOpen}>
      <DialogTrigger asChild>
        <Button variant="ghost" size="sm" disabled={isMember}>
          <Edit className="w-3 h-3 scale-[80%]" />
        </Button>
      </DialogTrigger>
      <DialogContent className="w-full sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Edit Knowledge Base</DialogTitle>
          <DialogDescription>
            Make changes to your knowledge base here. Click save when you're done.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit}>
          <div className="grid gap-4 py-4">
            <div className="grid grid-cols-4 items-center gap-4">
              <Label htmlFor="name" className="text-right">
                Name
              </Label>
              <div className="col-span-3 space-y-2">
                <Input
                  id="name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className={cn(errors.name && 'border-red-500')}
                />
                {errors.name && <p className="text-sm text-red-500">{errors.name}</p>}
              </div>
            </div>
            <div className="grid grid-cols-4 items-center gap-4">
              <Label htmlFor="description" className="text-right">
                Description
              </Label>
              <div className="col-span-3 space-y-2">
                <Textarea
                  id="description"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  className={cn('min-h-[100px]', errors.description && 'border-red-500')}
                />
                {errors.description && <p className="text-sm text-red-500">{errors.description}</p>}
              </div>
            </div>
          </div>
          {(errors.name === 'Failed to update. Please try again.' ||
            Object.keys(errors).length > 0) && (
            <Alert variant="destructive" className="my-4">
              <div className="flex items-center gap-2">
                <AlertCircle size={16} />
                <AlertDescription>
                  {errors.name === 'Failed to update. Please try again.'
                    ? 'Failed to update. Please try again.'
                    : 'Please correct the errors above before saving.'}
                </AlertDescription>
              </div>
            </Alert>
          )}
          <DialogFooter>
            <Button
              type="submit"
              disabled={isSubmitting || Object.keys(errors).length > 0 || isMember}
            >
              {isSubmitting ? 'Saving...' : 'Save changes'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
};
