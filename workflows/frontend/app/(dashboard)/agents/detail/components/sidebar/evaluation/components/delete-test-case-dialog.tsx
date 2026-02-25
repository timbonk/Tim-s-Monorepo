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

export interface DeleteTestCaseDialogProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: () => Promise<void>;
  testName?: string;
}

const DeleteTestCaseDialog = ({
  isOpen,
  onOpenChange,
  onConfirm,
  testName,
}: DeleteTestCaseDialogProps) => {
  const isMember = useIsMemberRole();
  const [isDeleting, setIsDeleting] = useState(false);

  async function handleConfirm() {
    setIsDeleting(true);
    try {
      await onConfirm();
      onOpenChange(false);
    } catch (error) {
      console.error('Error deleting test case:', error);
    } finally {
      setIsDeleting(false);
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <TrashIcon className="h-5 w-5 text-red-500" />
            Delete test case
          </DialogTitle>
          <DialogDescription>
            {testName ? (
              <>
                Are you sure you want to delete the test case &quot;
                <span className="font-medium">{testName}</span>&quot;?
                <div className="mt-2 text-amber-500">
                  This will also delete all associated test results.
                </div>
              </>
            ) : (
              <>
                Are you sure you want to delete this test case?
                <div className="mt-2 text-amber-500">
                  This will also delete all associated test results.
                </div>
              </>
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
            {isDeleting ? 'Deleting...' : 'Delete'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default DeleteTestCaseDialog;
