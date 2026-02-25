import { AgentTemplate } from '../../../types';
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
import { useDeleteAgent } from '../../../page.state';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';

interface DeleteAgentDialogProps {
  open: boolean;
  onOpenChange: (agent: AgentTemplate | null) => void;
  agentTemplate: AgentTemplate | null;
}

export const DeleteAgentDialog = ({
  open,
  onOpenChange,
  agentTemplate,
}: DeleteAgentDialogProps) => {
  const { mutateAsync: deleteAgent, isPending } = useDeleteAgent();
  const isMember = useIsMemberRole();

  if (!agentTemplate) return null;

  const handleConfirm = async (e: React.MouseEvent) => {
    e.preventDefault(); // Prevent the default action which would close the dialog

    try {
      await deleteAgent(agentTemplate.id);
      onOpenChange(null); // Only close the dialog after deletion is complete
    } catch (error) {
      console.error('Failed to delete agent:', error);
    }
  };

  return (
    <AlertDialog
      open={open}
      onOpenChange={(open) => {
        // Only allow closing if we're not in the middle of deleting
        if (!open) {
          onOpenChange(null);
        }
      }}
    >
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Delete agent</AlertDialogTitle>
          <AlertDialogDescription>
            Are you sure you want to delete {agentTemplate.name}? This action cannot be undone.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel disabled={isPending}>Cancel</AlertDialogCancel>
          <AlertDialogAction
            onClick={handleConfirm}
            disabled={isPending || isMember}
            className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
          >
            {isPending ? 'Deleting...' : 'Delete'}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
};
