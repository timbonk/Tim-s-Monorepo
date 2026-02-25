import { ExperimentStatus, TestResultStatus } from '@/app/(dashboard)/agents/types';
import { ResolutionStatus, TicketStatus } from '@/app/(dashboard)/tickets/types';
import { truncateString } from '@/lib/strings/truncateString';
import { cn } from '@/lib/utils';

interface StatusCellProps {
  status: TicketStatus | ExperimentStatus | TestResultStatus;
  className?: string;
  hideBackground?: boolean;
  isSecondary?: boolean;
}

export const StatusCell = ({ status, className, hideBackground, isSecondary }: StatusCellProps) => {
  let dotColor = '';

  if (isSecondary) {
    dotColor = 'bg-black';
  } else if (
    [TicketStatus.PENDING, TicketStatus.PROCESSING, TestResultStatus.DEVIATED].includes(
      status?.toLowerCase() as TicketStatus,
    )
  ) {
    dotColor = 'bg-yellow-500';
  } else if (
    [
      TicketStatus.APPROVED,
      TicketStatus.CLOSED,
      TicketStatus.STARTED,
      TicketStatus.LIVE.toLowerCase(),
      ResolutionStatus.RESOLVED,
      ExperimentStatus.RUNNING,
      TestResultStatus.PASSED,
    ].includes(status?.toLowerCase() as TicketStatus)
  ) {
    dotColor = 'bg-green-500';
  } else if (
    [TicketStatus.REJECTED, ResolutionStatus.UNRESOLVED, TestResultStatus.FAILED].includes(
      status?.toLowerCase() as TicketStatus,
    )
  ) {
    dotColor = 'bg-red-500';
  } else if ([ResolutionStatus.ABANDONED].includes(status?.toLowerCase() as ResolutionStatus)) {
    dotColor = 'bg-violet-500';
  } else if (
    [TicketStatus.USER_ENDED, TicketStatus.DRAFT.toLowerCase()].includes(
      status?.toLowerCase() as TicketStatus,
    )
  ) {
    dotColor = 'bg-blue-500';
  } else if ([TicketStatus.AGENT_ENDED].includes(status?.toLowerCase() as TicketStatus)) {
    dotColor = 'bg-green-500';
  } else if (
    [TicketStatus.TRANSFERRED, ResolutionStatus.TRANSFERRED, TestResultStatus.CANCELLED].includes(
      status?.toLowerCase() as TicketStatus,
    )
  ) {
    dotColor = 'bg-orange-500';
  } else {
    dotColor = 'bg-gray-400';
  }

  // Format by spitting underscore and capitalizing first letter of first word
  const formattedStatus = status
    ?.split('_')
    ?.map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    ?.join(' ');

  return (
    <div className="p-2 align-middle [&:has([role=checkbox])]:pr-0 [&>[role=checkbox]]:translate-y-[2px] select-text">
      <div
        className={cn(
          `inline-flex items-center rounded-md ${isSecondary ? 'text-secondary' : 'text-primary'} p-1 px-2 text-xs gap-2 ${hideBackground ? '' : 'bg-background-secondary/60 border border-border/30'}`,
          className,
        )}
      >
        <div className={cn('h-2 w-2 shrink-0 rounded-full', dotColor)}></div>
        <span>{truncateString({ str: formattedStatus })}</span>
      </div>
    </div>
  );
};
