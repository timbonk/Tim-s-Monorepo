import { Button } from '@/components/ui/button';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { Edit } from 'lucide-react';

interface EditButtonProps {
  onEdit: () => void;
  onSaveBeforeEdit: () => void;
}

export const EditButton = ({ onEdit, onSaveBeforeEdit }: EditButtonProps) => {
  const isMember = useIsMemberRole();

  return (
    <Button variant="default" size="sm" onClick={onEdit} disabled={isMember}>
      <Edit />
      <span className="flex gap-2 items-center">Edit agent</span>
    </Button>
  );
};
