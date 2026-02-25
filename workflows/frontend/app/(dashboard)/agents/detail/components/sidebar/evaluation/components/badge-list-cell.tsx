import { Badge } from '@/components/ui/badge';
import { TableCell } from '@/components/ui/table';
import { Copy } from 'lucide-react';
import { toast } from 'sonner';

interface BadgeListCellProps {
  items: string[];
  columnIndex: number;
  style?: React.CSSProperties;
  copyable?: boolean;
}

export const BadgeListCell = ({
  items,
  columnIndex,
  style,
  copyable = false,
}: BadgeListCellProps) => {
  const baseClasses = 'text-left pl-4 text-xs';

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text).then(
      () => {
        toast.success('Copied to clipboard');
      },
      (err) => {
        console.error('Could not copy text: ', err);
        toast.error('Failed to copy');
      },
    );
  };

  if (!items || items.length === 0) {
    return (
      <TableCell className={baseClasses} style={style}>
        <div className="flex items-start">-</div>
      </TableCell>
    );
  }

  const copyText = items.join(', ');

  return (
    <TableCell className={baseClasses} style={style}>
      <div className="flex justify-start items-start gap-2 w-full">
        <div className="flex flex-wrap gap-2 max-w-full">
          {items.map((item, idx) => (
            <Badge
              key={`${item}-${idx}`}
              variant="secondary"
              className="px-2.5 py-0.5 text-[11px] font-medium bg-blue-500/10 text-blue-400 hover:bg-blue-500/20 transition-colors border-blue-500/20"
            >
              {item}
            </Badge>
          ))}
        </div>
        {copyable && copyText && (
          <button
            onClick={(e) => {
              e.stopPropagation();
              copyToClipboard(copyText);
            }}
            className="mt-1 text-secondary hover:text-primary transition-colors"
            title="Copy to clipboard"
          >
            <Copy className="h-3.5 w-3.5" />
          </button>
        )}
      </div>
    </TableCell>
  );
};
