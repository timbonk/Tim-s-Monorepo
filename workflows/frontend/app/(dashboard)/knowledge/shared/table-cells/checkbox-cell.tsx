import { Checkbox } from '@/components/ui/checkbox';
import { TableCell } from '@/components/ui/table';

interface CheckboxCellProps {
  title: string;
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
}

export const CheckboxCell = ({ title, checked, onCheckedChange }: CheckboxCellProps) => {
  return (
    <TableCell onClick={(e) => e.stopPropagation()}>
      <div className="flex h-full items-center justify-center">
        <Checkbox
          checked={checked}
          onCheckedChange={(checked) => onCheckedChange(checked as boolean)}
          onClick={(e) => e.stopPropagation()}
          aria-label={`Select ${title}`}
        />
      </div>
    </TableCell>
  );
};
