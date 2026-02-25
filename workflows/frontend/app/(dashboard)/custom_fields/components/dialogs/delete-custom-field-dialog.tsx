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
import { CustomField } from '../../types';
import { toast } from 'sonner';
import { useCallback } from 'react';
import { UseMutateFunction } from '@tanstack/react-query';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';

interface DeleteCustomFieldDialogProps {
  isOpen: boolean;
  onClose: () => void;
  customField: CustomField;
  onSuccess: () => void;
  onDelete: UseMutateFunction<{ success: boolean }, Error, CustomField>;
}

const DeleteCustomFieldDialog = ({
  isOpen,
  onClose,
  customField,
  onSuccess,
  onDelete,
}: DeleteCustomFieldDialogProps) => {
  const isMember = useIsMemberRole();
  const handleDelete = useCallback(async () => {
    if (!customField) return;
    try {
      onDelete(customField);
      onSuccess();
      onClose();
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Failed to delete custom field';
      toast.error(errorMessage);
    }
  }, [customField, onDelete, onSuccess, onClose]);

  if (!customField) return null;

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Delete Custom Field</DialogTitle>
          <DialogDescription className="pt-6 pb-4">
            {`Are you sure you want to delete the custom field, "${customField.name}"? This action cannot be undone.`}
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button
            variant="destructive"
            onClick={handleDelete}
            disabled={!customField.id || isMember}
          >
            Delete
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default DeleteCustomFieldDialog;
