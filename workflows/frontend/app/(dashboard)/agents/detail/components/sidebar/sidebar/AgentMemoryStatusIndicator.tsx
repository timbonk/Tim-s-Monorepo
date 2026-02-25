import { useMemo } from 'react';
import { AgentMemoryStatusIndicator as AgentMemoryStatusIndicatorEnum } from '@/app/(dashboard)/agents/types';
import { cn } from '@/lib/utils';

interface AgentMemoryStatusProps {
  status?: AgentMemoryStatusIndicatorEnum;
}

export const AgentMemoryStatus = ({ status }: AgentMemoryStatusProps) => {
  const statusStyles = useMemo(() => {
    switch (status) {
      case AgentMemoryStatusIndicatorEnum.HIGH:
        return {
          dotColor: 'bg-green-500',
          textColor: 'text-primary',
        };
      case AgentMemoryStatusIndicatorEnum.LOW:
        return {
          dotColor: 'bg-yellow-400',
          textColor: 'text-primary',
        };
      case AgentMemoryStatusIndicatorEnum.FULL:
        return {
          dotColor: 'bg-red-600',
          textColor: 'text-red-600 font-bold',
        };
      default:
        return {
          dotColor: 'bg-gray-400',
          textColor: 'text-gray-400',
        };
    }
  }, [status]);

  const statusText = useMemo(() => {
    return status ? status.charAt(0).toUpperCase() + status.slice(1).toLowerCase() : 'Unknown';
  }, [status]);

  return (
    <div className="flex items-center gap-2 rounded-lg">
      <div className={cn('h-2 w-2 rounded-full', statusStyles.dotColor)} />
      <span className={cn('text-xs', statusStyles.textColor)}>Remaining memory: {statusText}</span>
    </div>
  );
};
