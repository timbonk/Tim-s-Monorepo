import { Eye, History, MessageSquare, Mic } from 'lucide-react';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { useAtomValue } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { AgentType } from '../../../types';

interface HistoryButtonProps {
  onHistory: () => void;
  isDemoVisible: boolean;
}

export const HistoryButton = ({ onHistory, isDemoVisible }: HistoryButtonProps) => {
  const selectedAgent = useAtomValue(selectedAgentAtom);

  return (
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger asChild>
          {isDemoVisible ? (
            <History
              className="w-6 h-6 hover:text-primary hover:cursor-pointer text-secondary"
              onClick={onHistory}
            />
          ) : selectedAgent?.agent_type === AgentType.CHAT ? (
            <MessageSquare
              className="w-6 h-6 hover:text-primary hover:cursor-pointer text-secondary"
              onClick={onHistory}
            />
          ) : (
            <Mic
              className="w-6 h-6 hover:text-primary hover:cursor-pointer text-secondary"
              onClick={onHistory}
            />
          )}
        </TooltipTrigger>
        <TooltipContent>{isDemoVisible ? 'View agent history' : 'Demo this agent'}</TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
};
