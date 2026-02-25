import { TableCell } from '@/components/ui/table';

interface SourceCellProps {
  source: string;
  onLinkClick: (e: React.MouseEvent<HTMLAnchorElement>, url: string) => void;
}

export const SourceCell = ({ source, onLinkClick }: SourceCellProps) => {
  return (
    <TableCell>
      <div className="max-w-[350px]">
        <a
          href={source}
          onClick={(e) => onLinkClick(e, source)}
          className="text-blue-500 hover:underline truncate block"
        >
          {source}
        </a>
      </div>
    </TableCell>
  );
};
