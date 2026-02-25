import ChatTab from '../ChatTab';
import { TicketMedium } from '@/app/(dashboard)/dashboard/types';
import { ChevronRight, X, MessageSquare } from 'lucide-react';
import React, { useState, useEffect, useCallback } from 'react';
import { useAtlasWebSocketContext } from '../../contexts/AtlasWebSocketContext';
import Image from 'next/image';
import { cn } from '@/lib/utils';
import { motion, AnimatePresence } from 'framer-motion';
import { MessageRole } from '@/app/(dashboard)/agents/types';
import { useAtom } from 'jotai';
import {
  atlasSidebarWidthAtom,
  atlasTicketReferencesAtom,
  AtlasReference,
} from '@/jotai/dashboard';
import { TicketReferenceBadge } from '../TicketReferenceBadge';
import { AtlasReferenceType } from '@/app/constants/atlasTools';
interface SearchWithChatProps {
  ticketMedium: TicketMedium;
  isOpen?: boolean;
  onOpenChange?: (open: boolean) => void;
  initialInput?: string;
}

const FAQ_ITEMS = [
  'How do I analyze ticket trends?',
  'Show me resolution rates',
  'What are common customer issues?',
  'Help me filter tickets',
];

const WelcomeSearchBar = ({
  onSend,
  disabled,
}: {
  onSend: (message: string) => void;
  disabled: boolean;
}) => {
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isDragOver, setIsDragOver] = useState(false);
  const [ticketReferences, setTicketReferences] = useAtom(atlasTicketReferencesAtom);
  const textareaRef = React.useRef<HTMLTextAreaElement>(null);

  const handleSend = () => {
    if (!input.trim() || isLoading || disabled) return;
    setIsLoading(true);
    onSend(input);
    setInput('');
    setTicketReferences([]); // Clear references after sending
    // Reset textarea height
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
    setTimeout(() => setIsLoading(false), 500);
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
        const ticketId = dropData.ticket_id || dropData.call_id || dropData.conversation_id;
        const ticketLabel = dropData.ticket_label;

        if (ticketId) {
          const isDuplicate = ticketReferences.some((ref) => ref.id === ticketId);
          if (!isDuplicate) {
            const newReference: AtlasReference = {
              type: AtlasReferenceType.TICKET,
              id: ticketId,
              label: ticketLabel,
              metadata: dropData.metadata
                ? {
                    ...dropData.metadata,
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

  // Auto-resize textarea based on content
  React.useEffect(() => {
    const textarea = textareaRef.current;
    if (textarea) {
      textarea.style.height = 'auto';
      const newHeight = Math.max(24, Math.min(textarea.scrollHeight, 200));
      textarea.style.height = `${newHeight}px`;
    }
  }, [input]);

  // Focus textarea when component mounts
  React.useEffect(() => {
    const textarea = textareaRef.current;
    if (textarea) {
      setTimeout(() => {
        textarea.focus();
      }, 100);
    }
  }, []);

  return (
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
          {/* Ticket reference badges */}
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
              disabled={disabled}
              className="flex-1 bg-transparent border-none outline-none text-primary text-sm z-50 resize-none overflow-y-auto placeholder:text-placeholder disabled:opacity-50 disabled:cursor-not-allowed"
              style={{
                pointerEvents: 'auto',
                maxHeight: '200px',
                minHeight: '24px',
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey && !isLoading && !disabled && input.trim()) {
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
              disabled={isLoading || !input.trim() || disabled}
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
  );
};

export const SearchWithChat = ({
  ticketMedium,
  isOpen: externalIsOpen,
  onOpenChange: externalOnOpenChange,
  initialInput = '',
}: SearchWithChatProps) => {
  const [internalIsOpen, setInternalIsOpen] = useState(false);
  const [hasAnimated, setHasAnimated] = useState(false);
  const [isAnimating, setIsAnimating] = useState(false);
  const [sidebarWidth, setSidebarWidth] = useAtom(atlasSidebarWidthAtom);
  const [isResizing, setIsResizing] = useState(false);
  const [ticketReferences, setTicketReferences] = useAtom(atlasTicketReferencesAtom);
  const { initialize, currentTicketMedium, messages, setMessages, sendMessage, isConnected } =
    useAtlasWebSocketContext();

  // Use either external or internal state for controlling the sheet
  const isOpen = externalIsOpen !== undefined ? externalIsOpen : internalIsOpen;
  const externalSetIsOpen = externalOnOpenChange || setInternalIsOpen;

  // Guard quick actions until we have an assistant message (welcome).
  const hasAssistantMessage = messages.some((m) => m.role === MessageRole.ASSISTANT);
  const canSendWelcomeInput = isConnected && hasAssistantMessage;

  // Handle close with animation delay
  const setIsOpen = useCallback(
    (open: boolean) => {
      if (!open && isOpen && !isAnimating) {
        // Closing - let animation play first
        setIsAnimating(true);
        // Wait for exit animation to complete (spring animation ~400ms)
        setTimeout(() => {
          externalSetIsOpen(false);
          setIsAnimating(false);
        }, 450);
      } else if (open) {
        // Opening - immediate
        externalSetIsOpen(open);
      }
    },
    [isOpen, isAnimating, externalSetIsOpen],
  );

  // Show welcome screen until the first user message exists
  const showWelcome =
    !Array.isArray(messages) || messages.every((m) => m.role !== MessageRole.USER);

  // Handle resize
  const handleMouseDown = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsResizing(true);
  }, []);

  useEffect(() => {
    if (!isResizing) return;

    const handleMouseMove = (e: MouseEvent) => {
      e.preventDefault();
      const newWidth = window.innerWidth - e.clientX;
      // Min width 400px, max 80% of screen
      const clampedWidth = Math.max(400, Math.min(newWidth, window.innerWidth * 0.8));
      setSidebarWidth(clampedWidth);
    };

    const handleMouseUp = (e: MouseEvent) => {
      e.preventDefault();
      setIsResizing(false);
    };

    document.addEventListener('mousemove', handleMouseMove);
    document.addEventListener('mouseup', handleMouseUp);
    // Prevent text selection during drag
    document.body.style.userSelect = 'none';
    document.body.style.cursor = 'ew-resize';

    return () => {
      document.removeEventListener('mousemove', handleMouseMove);
      document.removeEventListener('mouseup', handleMouseUp);
      document.body.style.userSelect = '';
      document.body.style.cursor = '';
    };
  }, [isResizing, setSidebarWidth]);

  // Initialize connection when sheet opens (or on mount if already open)
  useEffect(() => {
    if (isOpen) {
      // Force reinitialization if switching to a different medium.
      const shouldForce = currentTicketMedium !== null && currentTicketMedium !== ticketMedium;
      initialize(ticketMedium, [], shouldForce);
      // Mark as animated after opening
      if (!hasAnimated) {
        setHasAnimated(true);
      }
    } else {
      // Reset animation state when closed
      setHasAnimated(false);
      // Clear ticket references when sheet closes to prevent stale references
      setTicketReferences([]);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen, ticketMedium]);

  const handleFaqClick = (faq: string) => {
    // Send message immediately - WebSocket will queue if not connected yet
    const userMessage = {
      role: MessageRole.USER,
      content: faq,
      tool_call_id: null,
      tool_calls: null,
      timestamp: null,
      sources: [],
    };

    sendMessage(userMessage);
  };

  return (
    <AnimatePresence mode="wait">
      {(isOpen || isAnimating) && (
        <motion.div
          key="atlas-chat"
          className="fixed right-0 top-0 bottom-0 z-50 overflow-hidden border-l border-border/60 bg-background-color"
          style={{
            boxShadow: 'var(--atlas-panel-shadow-strong)',
            pointerEvents: 'auto',
            width: sidebarWidth,
            transition: isResizing ? 'none' : 'width 0.3s ease-out',
          }}
          initial={{
            x: sidebarWidth,
            opacity: 0,
          }}
          animate={{
            x: 0,
            opacity: 1,
          }}
          exit={{
            x: sidebarWidth,
            opacity: 0,
          }}
          transition={{
            type: 'spring',
            stiffness: 400,
            damping: 35,
          }}
        >
          {/* Resize Handle */}
          <div
            className={cn(
              'absolute left-0 top-0 bottom-0 w-3 cursor-ew-resize hover:bg-primary/10 transition-all duration-200 group z-50',
              isResizing && 'bg-primary/10',
            )}
            onMouseDown={handleMouseDown}
            style={{ marginLeft: '-2px' }}
          >
            <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 w-1 h-16 bg-transparent group-hover:bg-primary/40 rounded-full transition-all duration-200" />
          </div>
          {/* Close button */}
          <motion.div
            className="absolute right-6 top-5 z-20"
            initial={hasAnimated ? false : { opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: hasAnimated ? 0 : 0.2, duration: 0.3 }}
          >
            <button
              onClick={() => setIsOpen(false)}
              className="rounded-sm opacity-70 hover:opacity-100 transition-opacity"
            >
              <X className="h-4 w-4 text-secondary" />
              <span className="sr-only">Close</span>
            </button>
          </motion.div>

          {/* Logo and Title at top */}
          <motion.div
            className="absolute top-5 left-6 z-10 flex items-center gap-1.5"
            initial={hasAnimated ? false : { opacity: 0, x: -10 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: hasAnimated ? 0 : 0.15, duration: 0.3 }}
          >
            <Image
              src="/iconWhite.png"
              alt="Giga"
              width={20}
              height={20}
              className={cn('object-contain', 'invert')}
            />
            <span className="text-primary text-sm font-medium tracking-wide">Atlas</span>
          </motion.div>

          {/* New Chat Button */}
          <motion.div
            className="absolute top-5 right-16 z-20"
            initial={hasAnimated ? false : { opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: hasAnimated ? 0 : 0.2, duration: 0.3 }}
          >
            <button
              onClick={() => {
                // Start a new chat by reinitializing
                setMessages([]);
                // Clear ticket references when starting a new chat
                setTicketReferences([]);
                initialize(ticketMedium, [], true);
              }}
              className="rounded-sm opacity-70 hover:opacity-100 transition-opacity"
              title="New chat"
            >
              <MessageSquare className="h-4 w-4 text-secondary" />
              <span className="sr-only">New chat</span>
            </button>
          </motion.div>

          <AnimatePresence mode="sync" initial={false}>
            {showWelcome ? (
              /* Welcome Screen */
              <motion.div
                key="welcome"
                className="flex flex-col h-full relative"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 0.15 }}
              >
                <div className="flex-1 flex flex-col justify-center items-center px-8">
                  <div className="flex flex-col items-center gap-11 max-w-[337px]">
                    {/* Header */}
                    <div className="flex flex-col items-center gap-1.5">
                      <h1 className="text-[25px] font-semibold leading-[34px] text-center text-primary">
                        {messages.length > 0 && messages[0].role === MessageRole.ASSISTANT
                          ? typeof messages[0].content === 'string'
                            ? messages[0].content
                            : "Hi there! You're chatting with Atlas"
                          : "Hi there! You're chatting with Atlas"}
                      </h1>
                      <p className="text-[15px] leading-5 text-center text-secondary">
                        Ask Atlas anything
                      </p>
                    </div>

                    {/* FAQ Buttons */}
                    <div className="flex flex-col gap-3.5 w-full">
                      {FAQ_ITEMS.map((faq, index) => (
                        <button
                          key={index}
                          disabled={!canSendWelcomeInput}
                          className="flex items-center justify-between px-3 py-3 rounded-full transition-all duration-200 group relative overflow-hidden disabled:opacity-50 disabled:cursor-not-allowed"
                          style={{
                            background: 'var(--atlas-faq-bg)',
                            boxShadow: 'var(--atlas-panel-shadow)',
                          }}
                          onMouseEnter={(e) => {
                            if (!canSendWelcomeInput) return;
                            e.currentTarget.style.background = 'var(--atlas-faq-hover-bg)';
                            e.currentTarget.style.transform = 'translateX(4px)';
                          }}
                          onMouseLeave={(e) => {
                            if (!canSendWelcomeInput) return;
                            e.currentTarget.style.background = 'var(--atlas-faq-bg)';
                            e.currentTarget.style.transform = 'translateX(0px)';
                          }}
                          onClick={() => (!canSendWelcomeInput ? null : handleFaqClick(faq))}
                        >
                          <span className="text-[14px] leading-[17px] text-secondary group-hover:text-primary transition-colors duration-200">
                            {faq}
                          </span>
                          <div className="w-[17px] h-[17px] rounded-full flex items-center justify-center border border-border/60 group-hover:border-border transition-all duration-200">
                            <ChevronRight className="w-3 h-3 text-secondary group-hover:text-primary transition-colors duration-200" />
                          </div>
                        </button>
                      ))}
                    </div>
                  </div>
                </div>

                {/* Search Bar - Same as in ChatTab */}
                <WelcomeSearchBar
                  disabled={!canSendWelcomeInput}
                  onSend={(message) => {
                    // Send message immediately - WebSocket will queue if not connected yet
                    const userMessage = {
                      role: MessageRole.USER,
                      content: message,
                      tool_call_id: null,
                      tool_calls: null,
                      timestamp: null,
                      sources: [],
                      user_references:
                        ticketReferences.length > 0
                          ? {
                              references: ticketReferences,
                            }
                          : undefined,
                    };
                    sendMessage(userMessage);
                  }}
                />
              </motion.div>
            ) : (
              /* Chat Content */
              <motion.div
                key="chat"
                className="h-full pt-16"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 0.15 }}
              >
                <ChatTab initialInput={initialInput} ticketMedium={ticketMedium} />
              </motion.div>
            )}
          </AnimatePresence>
        </motion.div>
      )}
    </AnimatePresence>
  );
};
