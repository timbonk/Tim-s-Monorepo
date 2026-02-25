'use client';

import { KnowledgeBase } from '../../../types';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { AlertTriangle } from 'lucide-react';
import { useDeleteKnowledgeBase } from '../../../page.state';
import { toast } from 'sonner';

interface DeleteConfirmationDialogProps {
  isOpen: boolean;
  onClose: () => void;
  kb: KnowledgeBase;
}

export const DeleteConfirmationDialog = ({
  isOpen,
  onClose,
  kb,
}: DeleteConfirmationDialogProps) => {
  const { mutateAsync: deleteKnowledgeBase, isPending } = useDeleteKnowledgeBase();

  async function handleConfirm() {
    try {
      await deleteKnowledgeBase(kb.id);
      toast.success('Knowledge base deleted successfully');
      onClose();
    } catch (error) {
      console.error('Failed to delete:', error);
      toast.error('Failed to delete knowledge base');
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="min-w-[425px]">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2 text-destructive">
            <AlertTriangle className="h-5 w-5" />
            Confirm Deletion
          </DialogTitle>
          <DialogDescription>
            Are you sure you want to delete the knowledge base "{kb.name}"? This action cannot be
            undone.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" onClick={onClose} disabled={isPending}>
            Cancel
          </Button>
          <Button variant="destructive" onClick={handleConfirm} disabled={isPending}>
            {isPending ? (
              <span className="flex items-center gap-2">
                <div className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
                Deleting...
              </span>
            ) : (
              'Delete'
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
