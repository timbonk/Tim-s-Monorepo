'use client';

import { TicketMedium } from '../types';
import { MessageRole, OpenAIMessage } from '@/app/(dashboard)/agents/types';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { OpenAIMessageList } from '@/components/ui/chat/open-ai-message-list';
import { Input } from '@/components/ui/input';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Send, AlertCircle } from 'lucide-react';
import React, { useState, useEffect } from 'react';
import { useAtom, useAtomValue } from 'jotai';
import { orgConfigsAtom } from '@/jotai/auth';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import { useAtlasWebSocketContext } from '../contexts/AtlasWebSocketContext';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { cn } from '@/lib/utils';
import { atlasTicketReferencesAtom, AtlasReference } from '@/jotai/dashboard';
import { TicketReferenceBadge } from './TicketReferenceBadge';
import { AtlasReferenceType } from '@/app/constants/atlasTools';

interface ChatTabProps {
  initialInput?: string;
  ticketMedium: TicketMedium;
}

const ChatTab = ({ initialInput = '', ticketMedium }: ChatTabProps) => {
  const [input, setInput] = useState('');
  const [isDragOver, setIsDragOver] = useState(false);
  const [ticketReferences, setTicketReferences] = useAtom(atlasTicketReferencesAtom);
  const textareaRef = React.useRef<HTMLTextAreaElement>(null);
  const isGigaEmployee = useIsUserInGiga();
  const orgConfigs = useAtomValue(orgConfigsAtom);

  // Use the context instead of the hook to persist connection
  const {
    initialize,
    sendMessage,
    messages,
    setMessages,
    isConnected,
    isLoading,
    error,
    currentTicketMedium,
  } = useAtlasWebSocketContext();

  // Auto-resize textarea based on content
  useEffect(() => {
    const textarea = textareaRef.current;
    if (textarea) {
      textarea.style.height = 'auto';
      const newHeight = Math.max(24, Math.min(textarea.scrollHeight, 200));
      textarea.style.height = `${newHeight}px`;
    }
  }, [input]);

  // Focus textarea when component mounts
  useEffect(() => {
    const textarea = textareaRef.current;
    if (textarea) {
      setTimeout(() => {
        textarea.focus();
      }, 100);
    }
  }, []);

  // Handle initial input after connection is established
  useEffect(() => {
    if (
      initialInput &&
      messages.length === 0 &&
      isConnected &&
      currentTicketMedium === ticketMedium
    ) {
      const userMessage: OpenAIMessage = {
        role: MessageRole.USER,
        content: initialInput,
        tool_call_id: null,
        tool_calls: null,
        timestamp: null,
        sources: [],
      };
      sendMessage(userMessage);
    }
  }, [initialInput, isConnected, messages.length, sendMessage, ticketMedium, currentTicketMedium]);

  const handleSend = async () => {
    if (!input.trim()) return;

    // Create message with flexible user references
    const userMessage: OpenAIMessage = {
      role: MessageRole.USER,
      content: input,
      tool_call_id: null,
      tool_calls: null,
      timestamp: null,
      sources: [],
      // Add user_references with both simple IDs and detailed references
      user_references:
        ticketReferences.length > 0
          ? {
              // Keep simple ticket_ids for backwards compatibility
              ticket_ids: ticketReferences
                .filter((ref) => ref.type === AtlasReferenceType.TICKET)
                .map((ref) => ref.id),
              // Include detailed references with full context
              references: ticketReferences,
            }
          : undefined,
    };

    setInput('');
    // Reset textarea height
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }

    // Clear ticket references after sending
    setTicketReferences([]);

    sendMessage(userMessage);
  };

  // Handle drag and drop
  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);

    try {
      const data = e.dataTransfer.getData('application/json');
      if (data) {
        const dropData = JSON.parse(data);

        // Extract ticket ID and metadata
        const ticketId = dropData.ticket_id || dropData.call_id || dropData.conversation_id;
        const ticketLabel = dropData.ticket_label;

        if (ticketId) {
          // Check for duplicate
          const isDuplicate = ticketReferences.some((ref) => ref.id === ticketId);
          if (!isDuplicate) {
            // Create flexible reference with optional metadata
            const newReference: AtlasReference = {
              type: AtlasReferenceType.TICKET,
              id: ticketId,
              label: ticketLabel,
              // Include metadata if provided (for future use cases)
              metadata: dropData.metadata
                ? {
                    ...dropData.metadata,
                    // Optionally include full ticket data
                    full_data: dropData.include_full_data ? JSON.stringify(dropData) : undefined,
                  }
                : undefined,
            };
            setTicketReferences([...ticketReferences, newReference]);
          }
        }
      }
    } catch (error) {
      console.error('Failed to parse dropped ticket data:', error);
    }
  };

  const handleRemoveReference = (id: string) => {
    setTicketReferences(ticketReferences.filter((ref) => ref.id !== id));
  };

  const handleNewChat = async () => {
    setMessages([]);
    setInput('');
    // Clear ticket references when starting a new chat
    setTicketReferences([]);
    // Re-initialize for the same medium (forces a new session)
    await initialize(ticketMedium, [], true);
  };

  // Show error if Atlas is not configured
  if (!orgConfigs?.atlas_template_id) {
    return (
      <div className="flex flex-col h-full w-full max-w-4xl mx-auto p-4">
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>
            Atlas is not configured for this organization. Please contact support.
          </AlertDescription>
        </Alert>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full w-full overflow-hidden relative">
      {/* Connection status indicator */}
      {!isConnected && currentTicketMedium === ticketMedium && (
        <div className="px-4 py-2">
          <Alert>
            <AlertCircle className="h-4 w-4" />
            <AlertDescription>Connecting to Atlas...</AlertDescription>
          </Alert>
        </div>
      )}

      {/* Error indicator */}
      {error && (
        <div className="px-4 py-2">
          <Alert variant="destructive">
            <AlertCircle className="h-4 w-4" />
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        </div>
      )}

      {/* Chat Messages */}
      <div className="flex-1 overflow-hidden pb-28">
        <ScrollArea className="h-full w-full">
          <div className="px-4 py-2 pb-8 mx-auto max-w-3xl">
            <OpenAIMessageList
              messages={messages}
              isLoading={isLoading}
              showCopyButton={true}
              showToolCalls={isGigaEmployee}
              showAssistantBubble={false}
            />
          </div>
        </ScrollArea>
      </div>

      {/* Search Bar - Fixed at bottom */}
      <div className="absolute bottom-4 left-4 right-4 z-10 flex justify-center">
        <div className="relative w-full max-w-3xl">
          {/* Gradient glow effect */}
          <div
            className={cn(
              'absolute -inset-2 rounded-[24px] opacity-50 pointer-events-none transition-all',
              isDragOver && 'opacity-70 scale-105',
            )}
            style={{
              background: 'var(--atlas-glow)',
              filter: 'blur(20px)',
            }}
          />

          {/* Input container */}
          <div
            className={cn(
              'relative flex flex-col gap-2 px-4 py-3 rounded-[20px] transition-all',
              isDragOver && 'ring-2',
            )}
            style={{
              background: 'var(--atlas-panel-bg)',
              boxShadow: isDragOver
                ? `0 0 0 2px var(--atlas-panel-ring), var(--atlas-panel-shadow-strong)`
                : 'var(--atlas-panel-shadow)',
            }}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
          >
            {/* Reference badges (tickets, graphs, etc.) */}
            {ticketReferences.length > 0 && (
              <div className="max-h-[120px] overflow-y-auto pb-2 border-b border-border/60 scrollbar-thin scrollbar-thumb-border/60 scrollbar-track-transparent">
                <div className="flex flex-wrap gap-1.5">
                  {ticketReferences.map((ref) => (
                    <TicketReferenceBadge
                      key={ref.id}
                      ticketId={ref.id}
                      ticketLabel={ref.label}
                      onRemove={() => handleRemoveReference(ref.id)}
                    />
                  ))}
                </div>
              </div>
            )}

            {/* Input field row */}
            <div className="flex items-end gap-3">
              {/* Input field */}
              <textarea
                ref={textareaRef}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder={isDragOver ? 'Drop ticket here...' : 'Ask me anything'}
                className="flex-1 bg-transparent border-none outline-none text-primary text-sm z-50 resize-none overflow-y-auto placeholder:text-placeholder"
                style={{
                  pointerEvents: 'auto',
                  maxHeight: '200px',
                  minHeight: '24px',
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey && !isLoading && input.trim()) {
                    e.preventDefault();
                    handleSend();
                  }
                }}
                rows={1}
                autoFocus
              />

              {/* Send button */}
              <button
                onClick={handleSend}
                disabled={isLoading || !input.trim()}
                className="flex items-center justify-center gap-1.5 px-3 py-1.5 bg-primary text-input-secondary hover:bg-primary/90 rounded-full transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex-shrink-0"
              >
                {isLoading ? (
                  <div className="w-4 h-4 border-2 border-input-secondary border-t-transparent rounded-full animate-spin" />
                ) : (
                  <>
                    <svg
                      width="14"
                      height="14"
                      viewBox="0 0 15 15"
                      fill="none"
                      xmlns="http://www.w3.org/2000/svg"
                    >
                      <path
                        d="M3 2.5V12.5M7 5V10M11 6.5V8.5"
                        stroke="currentColor"
                        strokeWidth="1.5"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                    </svg>
                    <span className="text-[12px] font-medium">Send</span>
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default ChatTab;
