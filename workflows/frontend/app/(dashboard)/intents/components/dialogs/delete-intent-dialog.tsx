import { useState } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { useDeleteIntent } from '../../page.state';
import { BodySmall } from '@/components/typography/brand';

interface DeleteIntentDialogProps {
  isOpen: boolean;
  onClose: () => void;
  intent: {
    id: string;
    name: string;
    description: string;
  };
}

const DeleteIntentDialog: React.FC<DeleteIntentDialogProps> = ({ isOpen, onClose, intent }) => {
  const [isSubmitting, setIsSubmitting] = useState(false);
  const deleteIntent = useDeleteIntent();

  const handleDelete = async () => {
    setIsSubmitting(true);
    try {
      await deleteIntent.mutateAsync({
        id: intent.id,
        name: intent.name,
        description: intent.description,
      });
      onClose();
    } catch (error) {
      console.error('Failed to delete intent:', error);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Delete Intent</DialogTitle>
        </DialogHeader>
        <div className="space-y-4">
          <BodySmall>
            Are you sure you want to delete the intent "{intent.name}"? This action cannot be
            undone.
          </BodySmall>
          <div className="flex justify-end space-x-2">
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button
              type="button"
              variant="destructive"
              onClick={handleDelete}
              disabled={isSubmitting}
            >
              Delete
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
};

export default DeleteIntentDialog;
