'use client';

import React, { useMemo, useEffect } from 'react';
import Link from 'next/link';
import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
  DropdownMenuSeparator,
} from '@/components/ui/dropdown-menu';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { Clock, Copy, ExternalLink } from 'lucide-react';
import { formatDistanceToNow } from 'date-fns';
import { cn } from '@/lib/utils';
import { handleCopyText } from '@/app/utils/userActions/clipboard/copyText';
import { truncateString } from '@/lib/strings/truncateString';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { useAtom, useAtomValue } from 'jotai';
import {
  recentTestCallsAtom,
  filterExpiredCalls,
  generateTicketUrlForCall,
  type RecentTestCall,
} from '@/jotai/recent-test-calls';
import { selectedAgentAtom } from '@/jotai/agents';

const RecentTestCalls = () => {
  const [recentCallsStorage, setRecentCallsStorage] = useAtom(recentTestCallsAtom);
  const selectedAgent = useAtomValue(selectedAgentAtom);

  // Effect to clean up expired calls
  useEffect(() => {
    const filteredStorage = filterExpiredCalls(recentCallsStorage);
    if (filteredStorage.stored_at !== recentCallsStorage.stored_at) {
      setRecentCallsStorage(filteredStorage);
    }
  }, [recentCallsStorage, setRecentCallsStorage]);

  // Filter calls to only show those for the current agent template
  const recentCalls = useMemo(() => {
    const filteredStorage = filterExpiredCalls(recentCallsStorage);
    return selectedAgent?.agent_template?.id
      ? filteredStorage.calls.filter(
          (call) => call.agent_template_id === selectedAgent.agent_template.id,
        )
      : [];
  }, [recentCallsStorage, selectedAgent?.agent_template?.id]);

  const copyToClipboard = (text: string, label: string, event: React.MouseEvent) => {
    event.preventDefault();
    event.stopPropagation();
    handleCopyText(text, label);
  };

  if (recentCalls.length === 0) {
    return null; // Don't show anything if no recent calls
  }

  return (
    <TooltipProvider delayDuration={0}>
      <Tooltip>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <TooltipTrigger asChild>
              <Button
                variant="ghost"
                size="icon"
                className={cn(
                  'relative w-8 h-8 transition-all duration-200 hover:bg-hover mr-1',
                  'text-muted-foreground hover:text-foreground',
                )}
              >
                <div className="relative w-4 h-4 rounded-sm">
                  <Clock className="h-4 w-4 absolute" />
                </div>
              </Button>
            </TooltipTrigger>
          </DropdownMenuTrigger>
          <DropdownMenuContent
            align="end"
            className="w-80 max-w-[85vw] max-h-[80vh] overflow-hidden"
          >
            <div className="px-3 py-2 border-b">
              <div className="text-sm font-medium text-foreground">Recent Test Calls</div>
            </div>
            <div className="max-h-[calc(80vh-60px)] overflow-y-auto overflow-x-hidden">
              {recentCalls.map((call, index) => (
                <div key={call.call_id} className="relative">
                  <div className="p-3 space-y-2 hover:bg-accent/50 transition-colors overflow-hidden">
                    {/* Header with timestamp and external link */}
                    <div className="flex items-center justify-between">
                      <div className="text-xs text-muted-foreground">
                        {stringToSentenceCase(
                          formatDistanceToNow(new Date(call.created_at), {
                            addSuffix: true,
                          }),
                        )}
                      </div>
                      <Link
                        href={generateTicketUrlForCall(call.call_id)}
                        target="_blank"
                        rel="noopener noreferrer"
                        onClick={(e) => e.stopPropagation()}
                        className="flex items-center gap-1 text-xs text-secondary hover:text-primary transition-colors"
                      >
                        View ticket
                        <ExternalLink className="h-3 w-3" />
                      </Link>
                    </div>

                    {/* Call ID row */}
                    <div className="flex items-center justify-between gap-2 min-w-0">
                      <div className="flex items-center gap-2 text-primary min-w-0 flex-1">
                        <span className="text-[11px] text-muted-foreground">Call ID</span>
                        <div className="w-1 h-1 rounded-full bg-border" />
                        <button
                          onClick={(e) => copyToClipboard(call.call_id, 'Call ID', e)}
                          className="flex items-center gap-1 text-[11px] text-secondary hover:text-primary hover:cursor-pointer transition-colors font-sans"
                        >
                          {truncateString({
                            str: call.call_id,
                            length: 10,
                          })}
                          <Copy className="h-3 w-3" />
                        </button>
                      </div>
                    </div>

                    {/* Agent ID row */}
                    <div className="flex items-center justify-between gap-2 min-w-0">
                      <div className="flex items-center gap-2 text-primary min-w-0 flex-1">
                        <span className="text-[11px] text-muted-foreground">Agent ID</span>
                        <div className="w-1 h-1 rounded-full bg-border" />
                        <button
                          onClick={(e) => copyToClipboard(call.agent_id, 'Agent ID', e)}
                          className="flex items-center gap-1 text-[11px] text-secondary hover:text-primary hover:cursor-pointer transition-colors font-sans"
                        >
                          {truncateString({
                            str: call.agent_id,
                            length: 10,
                          })}
                          <Copy className="h-3 w-3" />
                        </button>
                      </div>
                    </div>
                  </div>
                  {index < recentCalls.length - 1 && <DropdownMenuSeparator />}
                </div>
              ))}
            </div>
          </DropdownMenuContent>
        </DropdownMenu>
        <TooltipContent side="left" className="px-3 py-1.5">
          View recent test calls
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
};

export default RecentTestCalls;
