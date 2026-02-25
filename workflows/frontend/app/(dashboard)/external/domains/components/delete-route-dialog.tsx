'use client';

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog';
import type { EmailRoute } from '@/app/(dashboard)/external/domains/types';

interface DeleteRouteDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  route: EmailRoute | null;
  onConfirm: () => void;
  isDeleting: boolean;
}

export const DeleteRouteDialog = ({
  open,
  onOpenChange,
  route,
  onConfirm,
  isDeleting,
}: DeleteRouteDialogProps) => {
  if (!route) return null;

  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Delete email route?</AlertDialogTitle>
          <AlertDialogDescription>
            This will remove routing for <strong>{route.email}</strong>. Incoming emails to this
            address will no longer be handled by an agent.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel disabled={isDeleting}>Cancel</AlertDialogCancel>
          <AlertDialogAction
            onClick={onConfirm}
            className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            disabled={isDeleting}
          >
            {isDeleting ? 'Deleting...' : 'Delete'}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
};
