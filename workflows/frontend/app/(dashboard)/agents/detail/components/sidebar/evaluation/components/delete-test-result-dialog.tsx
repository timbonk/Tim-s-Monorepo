import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { TrashIcon } from 'lucide-react';
import { useState } from 'react';

export interface DeleteTestResultDialogProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: () => Promise<void>;
  testDescription?: string;
  isGroupDeletion?: boolean;
  groupTestCount?: number;
}

const DeleteTestResultDialog = ({
  isOpen,
  onOpenChange,
  onConfirm,
  testDescription,
  isGroupDeletion = false,
  groupTestCount = 0,
}: DeleteTestResultDialogProps) => {
  const isMember = useIsMemberRole();
  const [isDeleting, setIsDeleting] = useState(false);

  async function handleConfirm() {
    setIsDeleting(true);
    try {
      await onConfirm();
      onOpenChange(false);
    } catch (error) {
      console.error('Error deleting test result:', error);
    } finally {
      setIsDeleting(false);
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            {isGroupDeletion ? 'Delete test group' : 'Delete test result'}
          </DialogTitle>
          <DialogDescription className="pt-4 text-secondary">
            {isGroupDeletion ? (
              <>Are you sure you want to delete all {groupTestCount} test results in this group?</>
            ) : testDescription ? (
              <>
                Are you sure you want to delete the test result for &quot;
                <span className="font-medium">{testDescription}</span>
                &quot;?
              </>
            ) : (
              <>Are you sure you want to delete this test result?</>
            )}
          </DialogDescription>
        </DialogHeader>

        <DialogFooter className="mt-4 flex sm:justify-between">
          <DialogClose asChild>
            <Button type="button" variant="outline">
              Cancel
            </Button>
          </DialogClose>
          <Button
            variant="destructive"
            onClick={handleConfirm}
            disabled={isDeleting || isMember}
            className="gap-2"
          >
            {isDeleting
              ? 'Deleting...'
              : isGroupDeletion
                ? `Delete Group (${groupTestCount})`
                : 'Delete'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default DeleteTestResultDialog;
