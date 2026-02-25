'use client';

import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { useDeleteTag } from '../../page.state';
import { Tag } from '../../types';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';

interface DeleteTagDialogProps {
  isOpen: boolean;
  onClose: () => void;
  tag: Tag;
}

const DeleteTagDialog = ({ isOpen, onClose, tag }: DeleteTagDialogProps) => {
  const { mutateAsync: deleteTag, isPending: isDeleting } = useDeleteTag();
  const isMember = useIsMemberRole();

  async function handleDelete() {
    try {
      await deleteTag(tag);
      onClose();
    } catch (error) {
      // Error handling done in the mutation
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Delete tag</DialogTitle>
          <DialogDescription className="pt-6 pb-4">
            Are you sure you want to delete the tag, {tag.name}? This action cannot be undone.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button
            variant="destructive"
            onClick={handleDelete}
            disabled={isDeleting || !tag.id || isMember}
          >
            {isDeleting ? 'Deleting...' : 'Delete'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default DeleteTagDialog;
