import { timeAgo } from '@/app/(dashboard)/utils';
import Typography from '@/app/components/dashboard/typography';
import { TableCell } from '@/components/ui/table';

interface UpdatedAtCellProps {
  date: number;
}

export const UpdatedAtCell = ({ date }: UpdatedAtCellProps) => {
  return (
    <TableCell className="text-left min-w-32 pr-6">
      <Typography type="p">{timeAgo(date)}</Typography>
    </TableCell>
  );
};
