import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';

interface LinkConfirmationModalProps {
  isOpen: boolean;
  onOpenLink: () => void;
  onCancel: () => void;
  url: string;
}

export const LinkConfirmationModal = ({
  isOpen,
  onOpenLink,
  onCancel,
  url,
}: LinkConfirmationModalProps) => {
  return (
    <Dialog open={isOpen} onOpenChange={onCancel}>
      <DialogContent className="sm:max-w-[600px] p-6">
        <DialogHeader className="space-y-3">
          <DialogTitle className="text-xl">Open External Link</DialogTitle>
          <DialogDescription>
            <div className="flex flex-col gap-4">
              <span className="text-sm font-medium">You are about to open:</span>
              <code className="text-sm text-muted-foreground bg-muted rounded-lg p-3 break-all">
                {url}
              </code>
              <span className="text-sm ">Do you want to proceed?</span>
            </div>
          </DialogDescription>
        </DialogHeader>
        <DialogFooter className="mt-6 gap-3">
          <Button variant="outline" onClick={onCancel}>
            Cancel
          </Button>
          <Button onClick={onOpenLink}>Open Link</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
