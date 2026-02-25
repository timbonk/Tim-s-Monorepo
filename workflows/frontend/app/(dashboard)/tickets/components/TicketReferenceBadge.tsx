import { X } from 'lucide-react';
import { cn } from '@/lib/utils';

interface TicketReferenceBadgeProps {
  ticketId: string;
  ticketLabel?: string;
  onRemove?: () => void;
  className?: string;
}

/**
 * Cursor-style reference badge for displaying ticket references in Atlas
 * Similar to how Cursor shows file references as compact chips
 */
export const TicketReferenceBadge = ({
  ticketId,
  ticketLabel,
  onRemove,
  className,
}: TicketReferenceBadgeProps) => {
  const displayText = ticketLabel || ticketId;

  return (
    <div
      className={cn(
        'inline-flex items-center gap-1 px-2 py-1 rounded-md text-xs font-medium',
        'bg-violet-500/20 text-primary border border-violet-500/40',
        'hover:bg-violet-500/30 transition-colors',
        className,
      )}
    >
      <span className="max-w-[120px] truncate">{displayText}</span>
      {onRemove && (
        <button
          onClick={(e) => {
            e.stopPropagation();
            onRemove();
          }}
          className="hover:bg-violet-500/50 rounded-sm transition-colors p-0.5"
          aria-label={`Remove ${displayText}`}
        >
          <X className="h-3 w-3" />
        </button>
      )}
    </div>
  );
};
