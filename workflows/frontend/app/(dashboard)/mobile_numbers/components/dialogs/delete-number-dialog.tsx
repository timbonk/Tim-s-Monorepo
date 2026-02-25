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
import { useDeleteMobileNumber } from '../../page.state';
import { Providers } from '../../types';
import { formatPhoneNumber } from '@/lib/formatters/formatPhoneNumber';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';

interface DeleteNumberDialogProps {
  isOpen: boolean;
  onClose: () => void;
  mobileNumber: { id: string; number: string; provider: Providers };
}

const DeleteNumberDialog = ({ isOpen, onClose, mobileNumber }: DeleteNumberDialogProps) => {
  const isMember = useIsMemberRole();
  const { mutateAsync: deleteNumber, isPending: isDeleting } = useDeleteMobileNumber();

  async function handleDelete() {
    try {
      await deleteNumber({
        numberId: mobileNumber.id,
        provider: mobileNumber.provider,
      });
      onClose();
    } catch (error) {
      // Error handling is done in the mutation
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Delete Mobile Number</DialogTitle>
          <DialogDescription className="pt-6 pb-4">
            Are you sure you want to delete the mobile number{' '}
            {formatPhoneNumber(mobileNumber.number)}? This action cannot be undone.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button variant="destructive" onClick={handleDelete} disabled={isDeleting || isMember}>
            {isDeleting ? 'Deleting...' : 'Delete'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default DeleteNumberDialog;
