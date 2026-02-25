'use client';

import React, { useMemo, useEffect } from 'react';
import Link from 'next/link';
import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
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
  recentTestChatsAtom,
  filterExpiredChats,
  generateTicketUrlForChat,
} from '@/jotai/recent-test-chats';
import { selectedAgentAtom } from '@/jotai/agents';

const RecentTestChats = () => {
  const [recentChatsStorage, setRecentChatsStorage] = useAtom(recentTestChatsAtom);
  const selectedAgent = useAtomValue(selectedAgentAtom);

  // Effect to clean up expired chats
  useEffect(() => {
    const filteredStorage = filterExpiredChats(recentChatsStorage);
    if (filteredStorage.stored_at !== recentChatsStorage.stored_at) {
      setRecentChatsStorage(filteredStorage);
    }
  }, [recentChatsStorage, setRecentChatsStorage]);

  // Filter chats to only show those for the current agent template
  const recentChats = useMemo(() => {
    const filteredStorage = filterExpiredChats(recentChatsStorage);
    return selectedAgent?.agent_template?.id
      ? filteredStorage.chats.filter(
          (chat) => chat.agent_template_id === selectedAgent.agent_template.id,
        )
      : [];
  }, [recentChatsStorage, selectedAgent?.agent_template?.id]);

  const copyToClipboard = (text: string, label: string, event: React.MouseEvent) => {
    event.preventDefault();
    event.stopPropagation();
    handleCopyText(text, label);
  };

  if (recentChats.length === 0) {
    return null; // Don't show anything if no recent chats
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
                  'relative w-8 h-8 transition-all duration-200 hover:bg-hover',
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
              <div className="text-sm font-medium text-foreground">Recent Test Chats</div>
            </div>
            <div className="max-h-[calc(80vh-60px)] overflow-y-auto overflow-x-hidden">
              {recentChats.map((chat, index) => (
                <div key={chat.chat_id} className="relative">
                  <div className="p-3 space-y-2 hover:bg-accent/50 transition-colors overflow-hidden">
                    {/* Header with timestamp and external link */}
                    <div className="flex items-center justify-between">
                      <div className="text-xs text-muted-foreground">
                        {stringToSentenceCase(
                          formatDistanceToNow(new Date(chat.created_at), {
                            addSuffix: true,
                          }),
                        )}
                      </div>
                      <Link
                        href={generateTicketUrlForChat(chat.chat_id)}
                        target="_blank"
                        rel="noopener noreferrer"
                        onClick={(e) => e.stopPropagation()}
                        className="flex items-center gap-1 text-xs text-secondary hover:text-primary transition-colors"
                      >
                        View ticket
                        <ExternalLink className="h-3 w-3" />
                      </Link>
                    </div>

                    {/* Chat ID row */}
                    <div className="flex items-center justify-between gap-2 min-w-0">
                      <div className="flex items-center gap-2 text-primary min-w-0 flex-1">
                        <span className="text-[11px] text-muted-foreground">Chat ID</span>
                        <div className="w-1 h-1 rounded-full bg-border" />
                        <button
                          onClick={(e) => copyToClipboard(chat.chat_id, 'Chat ID', e)}
                          className="flex items-center gap-1 text-[11px] text-secondary hover:text-primary hover:cursor-pointer transition-colors font-sans"
                        >
                          {truncateString({
                            str: chat.chat_id,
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
                          onClick={(e) => copyToClipboard(chat.agent_id, 'Agent ID', e)}
                          className="flex items-center gap-1 text-[11px] text-secondary hover:text-primary hover:cursor-pointer transition-colors font-sans"
                        >
                          {truncateString({
                            str: chat.agent_id,
                            length: 10,
                          })}
                          <Copy className="h-3 w-3" />
                        </button>
                      </div>
                    </div>
                  </div>
                  {index < recentChats.length - 1 && <DropdownMenuSeparator />}
                </div>
              ))}
            </div>
          </DropdownMenuContent>
        </DropdownMenu>
        <TooltipContent side="left" className="px-3 py-1.5">
          View recent test chats
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
};

export default RecentTestChats;
