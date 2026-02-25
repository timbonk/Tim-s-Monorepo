import {
  CircleMinus,
  Headset,
  Forward,
  PhoneMissed,
  MessageSquare,
  ArrowRight,
  XCircle,
} from 'lucide-react';
import { SessionAnalysis, TicketMedium } from '@/app/(dashboard)/tickets/types';
import { ResolutionStatus } from '@/app/(dashboard)/tickets/types';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import { CheckCheck } from 'lucide-react';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';

// Resolution Status Badge Component
export const ResolutionStatusBadge = ({
  session_analysis,
  isBold = true,
  ticketMedium = TicketMedium.VOICE,
  transferReason,
}: {
  session_analysis: SessionAnalysis;
  isBold?: boolean;
  ticketMedium?: TicketMedium;
  transferReason?: string | null;
}) => {
  const isInGiga = useIsUserInGiga();
  const status: ResolutionStatus = session_analysis.resolution_status;

  if (!session_analysis.resolution_status) {
    return null;
  }

  const getTransferredLabel = () => {
    if (status === ResolutionStatus.TRANSFERRED && transferReason) {
      return `Transferred: ${stringToSentenceCase(transferReason)}`;
    }
    return 'Transferred';
  };

  const tagToDisplayName = {
    [ResolutionStatus.RESOLVED]: 'Resolved',
    [ResolutionStatus.UNRESOLVED]: 'Unresolved',
    [ResolutionStatus.ABANDONED]: 'Abandoned',
    [ResolutionStatus.NOT_APPLICABLE]: 'Resolution not applicable',
    [ResolutionStatus.TRANSFERRED]: getTransferredLabel(),
  };

  const getStatusStyles = (status: ResolutionStatus) => {
    if (status === ResolutionStatus.RESOLVED) {
      return 'bg-green-500/20 dark:bg-green-500/40 text-green-700 dark:text-green-100 border border-green-500/30 dark:border-green-500/40'; // Green for resolved
    } else if (status === ResolutionStatus.UNRESOLVED) {
      return 'bg-blue-500/20 dark:bg-blue-500/40 text-blue-700 dark:text-blue-100 border border-blue-500/30 dark:border-blue-500/40'; // Blue for unresolved
    } else if (status === ResolutionStatus.TRANSFERRED) {
      return 'bg-orange-500/20 dark:bg-orange-500/40 text-orange-700 dark:text-orange-100 border border-orange-500/30 dark:border-orange-500/40'; // Orange for transferred
    } else if (status === ResolutionStatus.ABANDONED) {
      return 'bg-violet-500/20 dark:bg-violet-500/40 text-violet-700 dark:text-violet-100 border border-violet-500/30 dark:border-violet-500/40'; // Violet for abandoned
    } else {
      return 'bg-gray-500/20 dark:bg-gray-500/40 text-gray-700 dark:text-gray-100 border border-gray-500/30 dark:border-gray-500/40'; // Gray for not applicable
    }
  };

  const getStatusIcon = (status: ResolutionStatus) => {
    if (status === ResolutionStatus.RESOLVED) {
      return <CheckCheck className="h-3.5 w-3.5" />;
    } else if (status === ResolutionStatus.UNRESOLVED) {
      return <CircleMinus className="h-3.5 w-3.5" />;
    } else if (status === ResolutionStatus.TRANSFERRED) {
      // Use appropriate transfer icon based on medium
      return ticketMedium === TicketMedium.CHAT ? (
        <ArrowRight className="h-3.5 w-3.5" />
      ) : (
        <Forward className="h-3.5 w-3.5" />
      );
    } else if (status === ResolutionStatus.ABANDONED) {
      // Use appropriate abandoned icon based on medium
      return ticketMedium === TicketMedium.CHAT ? (
        <XCircle className="h-3.5 w-3.5" />
      ) : (
        <PhoneMissed className="h-3.5 w-3.5" />
      );
    } else {
      // Use appropriate default icon based on medium
      return ticketMedium === TicketMedium.CHAT ? (
        <MessageSquare className="h-3.5 w-3.5" />
      ) : (
        <Headset className="h-3.5 w-3.5" />
      );
    }
  };

  return (
    <div className="relative group/resolution-badge">
      <div
        className={`items-center rounded-full px-3 py-1 text-xs ${getStatusStyles(status)} ${isBold ? 'font-medium' : 'font-normal'} shadow-sm flex gap-1.5`}
      >
        {getStatusIcon(status)}
        {tagToDisplayName[status]}
      </div>
    </div>
  );
};
