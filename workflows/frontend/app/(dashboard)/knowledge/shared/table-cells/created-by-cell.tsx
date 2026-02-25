import { TableCell } from '@/components/ui/table';
import { User } from 'lucide-react';

interface UserCellProps {
  text: string;
}

export const UserCell = ({ text }: UserCellProps) => {
  return (
    <TableCell>
      <div className="flex items-center gap-2">
        <User className="h-4 w-4 text-muted-foreground" />
        <span>{text}</span>
      </div>
    </TableCell>
  );
};
