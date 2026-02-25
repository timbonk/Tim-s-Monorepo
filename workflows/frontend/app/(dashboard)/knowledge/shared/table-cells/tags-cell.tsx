import { Badge } from '@/components/ui/badge';
import { TableCell } from '@/components/ui/table';

interface TagsCellProps {
  tags: string[];
}

export const TagsCell = ({ tags }: TagsCellProps) => {
  return (
    <TableCell>
      <div className="flex gap-2.5 flex-wrap">
        {tags.map((tag) => (
          <Badge
            key={tag}
            variant="secondary"
            className="px-3 py-1 text-sm font-light bg-muted-foreground/10 hover:bg-muted-foreground/20 transition-colors"
          >
            {tag}
          </Badge>
        ))}
      </div>
    </TableCell>
  );
};
