import React, { useCallback } from 'react';
import { Ticket, Trash2 } from 'lucide-react';
import { cn } from '@/lib/utils';
import { formatNumber } from '@/app/utils/numbers';
import CheckIcon from '@/app/components/icons/nucleo/outline/check';
import type { TicketSet } from '../../../types';

const BADGE_COLORS = [
  '#ef5f00',
  '#ab6400',
  '#0d9b8a',
  '#953ea3',
  '#60b3d7',
  '#e54d2e',
  '#b0e64c',
  '#ab4aba',
  '#cea37e',
  '#6550b9',
  '#cf3897',
  '#3e63dd',
  '#e5484d',
  '#46a758',
  '#f76b15',
];

function getBadgeColor(index: number): string {
  return BADGE_COLORS[index % BADGE_COLORS.length];
}

interface TicketSetRowProps {
  ticketSet: TicketSet;
  index: number;
  isSelected: boolean;
  onSelect: (id: string | null) => void;
  onDelete?: (ticketSet: TicketSet) => void;
}

export const TicketSetRow = React.memo(function TicketSetRow({
  ticketSet,
  index,
  isSelected,
  onSelect,
  onDelete,
}: TicketSetRowProps) {
  const handleClick = useCallback(() => onSelect(ticketSet.id), [onSelect, ticketSet.id]);
  const handleDelete = useCallback(
    (e: React.MouseEvent<HTMLButtonElement>) => {
      e.preventDefault();
      e.stopPropagation();
      onDelete?.(ticketSet);
    },
    [onDelete, ticketSet],
  );
  const badgeColor = getBadgeColor(index);

  return (
    <div
      className={cn(
        'group flex items-center gap-1 h-7 pl-1 pr-1 py-1.5 rounded-lg w-full transition-colors hover:bg-black/[0.04]',
        isSelected && 'bg-black/[0.04]',
      )}
    >
      <button
        type="button"
        onClick={handleClick}
        className="flex flex-1 items-center gap-2 min-w-0 text-left"
      >
        <div className="flex flex-1 items-center gap-2 min-w-0">
          <div
            className="flex items-center justify-center size-5 rounded-[5px] shrink-0 border-[0.75px] border-black/[0.15]"
            style={{ backgroundColor: badgeColor }}
          >
            <Ticket className="size-3 text-white" />
          </div>
          <span className="text-[12px] font-medium leading-4 text-[#202020] truncate">
            {ticketSet.name}
          </span>
        </div>
      </button>

      <div className="flex items-center gap-1 shrink-0">
        {isSelected ? (
          <CheckIcon className="size-3 shrink-0" width={12} height={12} />
        ) : (
          <span className="text-[12px] leading-4 text-[#8d8d8d] shrink-0 text-right tabular-nums">
            {formatNumber(ticketSet.ticket_count, { compact: false })}
          </span>
        )}
        {onDelete && (
          <button
            type="button"
            onClick={handleDelete}
            className="flex items-center justify-center size-5 rounded-md shrink-0 text-[#8d8d8d] hover:text-[#e5484d] hover:bg-black/[0.04] opacity-0 group-hover:opacity-100 focus:opacity-100 transition-all"
            aria-label={`Delete ticket set ${ticketSet.name}`}
          >
            <Trash2 className="size-3" />
          </button>
        )}
      </div>
    </div>
  );
});
