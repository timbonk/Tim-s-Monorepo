import {
  MessageRole,
  OpenAIMessage,
  ContentItem,
  TextInput,
  ImageInput,
  ChatWithStats_GeneratedCodeType,
  ChatWithStatsToolCallCodeType,
  ChatWithStatsToolCallTitle,
} from '@/app/(dashboard)/agents/types';
import { cn } from '@/lib/utils';
import { formatDistanceToNow } from 'date-fns';
import { motion, AnimatePresence } from 'framer-motion';
import Image from 'next/image';
import { useState, useEffect, useRef } from 'react';
import { chatWithAIGuideInfoList } from '@/app/lists/chat_with_ai_guide_info_list';
import EmptyCardForGrid from '@/components/cards/emptyCards/emptyCardForGrid';
import ReactMarkdown from 'react-markdown';
import { openAIMessageContentToString } from '@/app/utils/messages/openAIMessageContentToString';
import { CheckIcon, ChevronDown, ChevronUp, Copy, FileDigit, Database } from 'lucide-react';
import { BodySmall } from '@/components/typography/brand/Body';
import { debounce } from 'lodash';
import {
  ToolResponseMessage,
  ToolCallMessage,
  VariableStoreMessage,
} from '@/app/(dashboard)/agents/detail/components/side-windows/voice-chat/components/message-list';
import { extractGeneratedCode } from '@/lib/openAIMessages/extractGeneratedCode';

// Using shared util: extractGeneratedCode

// Helper function to get language string from enum
const getLanguageString = (type: ChatWithStats_GeneratedCodeType): string => {
  return type === ChatWithStats_GeneratedCodeType.ELASTICSEARCH
    ? ChatWithStatsToolCallCodeType.JSON
    : ChatWithStatsToolCallCodeType.PYTHON;
};

// Component to display generated code inline
const InlineGeneratedCode = ({ message }: { message: OpenAIMessage }) => {
  const [expandedCodes, setExpandedCodes] = useState<Set<string>>(new Set());
  const generatedCodes = extractGeneratedCode(message);

  if (generatedCodes.length === 0) {
    return null;
  }

  const toggleCodeExpanded = (id: string) => {
    const newExpanded = new Set(expandedCodes);
    if (newExpanded.has(id)) {
      newExpanded.delete(id);
    } else {
      newExpanded.add(id);
    }
    setExpandedCodes(newExpanded);
  };

  const getLanguage = (type: ChatWithStats_GeneratedCodeType) => {
    return getLanguageString(type);
  };

  const getIcon = (type: ChatWithStats_GeneratedCodeType) => {
    return type === ChatWithStats_GeneratedCodeType.ELASTICSEARCH ? Database : FileDigit;
  };

  const getTitle = (type: ChatWithStats_GeneratedCodeType) => {
    return type === ChatWithStats_GeneratedCodeType.ELASTICSEARCH
      ? ChatWithStatsToolCallTitle.JSON
      : ChatWithStatsToolCallTitle.PYTHON;
  };

  return (
    <div className="flex justify-start w-full max-w-[80%]">
      <div className="w-full space-y-2">
        {generatedCodes.map((code, index) => {
          const Icon = getIcon(code.type);
          const isExpanded = expandedCodes.has(code.id);

          return (
            <div
              key={code.id}
              className="rounded-lg py-2 px-3 bg-purple-500/10 dark:bg-purple-900/40 border border-purple-500/20 dark:border-purple-700/30 text-primary w-full"
            >
              <div
                className="flex items-center justify-between text-purple-600 dark:text-purple-300 text-sm cursor-pointer hover:text-purple-700 dark:hover:text-purple-100 transition-colors"
                onClick={() => toggleCodeExpanded(code.id)}
              >
                <div className="flex items-center gap-3">
                  <div className="flex items-center justify-center w-6 h-6 rounded-full bg-purple-500/20 dark:bg-purple-600/30 text-purple-600 dark:text-purple-200 font-bold text-xs border border-purple-500/30 dark:border-purple-500/40">
                    {index + 1}
                  </div>
                  <Icon className="w-4 h-4" />
                  <span className="font-medium">{getTitle(code.type)}</span>
                </div>
                <div className="text-purple-600 dark:text-purple-300">
                  {isExpanded ? (
                    <ChevronUp className="w-4 h-4" />
                  ) : (
                    <ChevronDown className="w-4 h-4" />
                  )}
                </div>
              </div>

              <AnimatePresence initial={false}>
                {isExpanded && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.2 }}
                    className="w-full overflow-hidden"
                  >
                    <div className="mb-1 pt-4 w-full">
                      <div className="text-xs text-purple-600 dark:text-purple-300 mb-1">
                        Generated Code:
                      </div>
                      <div className="w-full">
                        <pre className="text-xs bg-primary/5 dark:bg-black/20 rounded p-2 overflow-x-auto break-words whitespace-pre-wrap w-full text-primary font-mono">
                          <code className={`language-${getLanguage(code.type)}`}>
                            {code.type === ChatWithStats_GeneratedCodeType.ELASTICSEARCH
                              ? (() => {
                                  try {
                                    let parsed: unknown = JSON.parse(code.code);
                                    if (typeof parsed === 'string') {
                                      try {
                                        parsed = JSON.parse(parsed);
                                      } catch {}
                                    }
                                    return JSON.stringify(parsed, null, 2);
                                  } catch {
                                    return code.code;
                                  }
                                })()
                              : code.code}
                          </code>
                        </pre>
                      </div>
                    </div>
                    <div className="text-xs text-secondary mt-1">Tool ID: {code.id}</div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          );
        })}
      </div>
    </div>
  );
};

interface MessageListProps {
  messages: OpenAIMessage[];
  isLoading?: boolean;
  loadingMessages?: string[];
  showCopyButton?: boolean;
  showTimestamps?: boolean;
  showToolCalls?: boolean;
  showAssistantBubble?: boolean;
}

const tableStyles = {
  table: 'min-w-full border-collapse my-4',
  th: 'border border-border px-4 py-2 bg-background text-left font-medium text-primary',
  td: 'border border-border px-4 py-2 text-secondary',
  wrapper: 'overflow-x-auto my-4 max-w-full',
};

const messageVariants = {
  initial: {
    opacity: 0,
    y: 10,
  },
  animate: {
    opacity: 1,
    y: 0,
    transition: {
      duration: 0.15,
    },
  },
  exit: {
    opacity: 0,
    transition: {
      duration: 0.15,
    },
  },
};

export const OpenAIMessageList = ({
  messages,
  isLoading,
  loadingMessages = [],
  showCopyButton = false,
  showTimestamps = true,
  showToolCalls = false,
  showAssistantBubble = true,
}: MessageListProps) => {
  const [loadingMessageIndex, setLoadingMessageIndex] = useState(0);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const [showNewMessageButton, setShowNewMessageButton] = useState(false);
  const [messageCount, setMessageCount] = useState(messages.length);
  const containerRef = useRef<HTMLDivElement>(null);
  const [lastLoadingState, setLastLoadingState] = useState(isLoading);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    setShowNewMessageButton(false);
  };

  // Create a debounced scroll handler using lodash
  const handleScroll = (e: Event) => {
    // Get the scrollable container
    const findScrollContainer = (element: HTMLElement | null): HTMLElement | null => {
      if (!element) return null;
      if (element.scrollHeight > element.clientHeight) {
        return element;
      }
      return element.parentElement ? findScrollContainer(element.parentElement) : null;
    };

    const scrollContainer = findScrollContainer(containerRef.current);

    if (scrollContainer) {
      const isAtBottom =
        Math.abs(
          scrollContainer.scrollHeight - scrollContainer.scrollTop - scrollContainer.clientHeight,
        ) < 50;

      if (isAtBottom && showNewMessageButton) {
        setShowNewMessageButton(false);
      }
    }
  };

  // Create a debounced handler to know when to hide show message button
  const debouncedHandleScroll = debounce(handleScroll, 200);
  useEffect((): void | (() => void) => {
    const findScrollContainer = (element: HTMLElement | null): HTMLElement | null => {
      if (!element) return null;
      if (element.scrollHeight > element.clientHeight) {
        return element;
      }
      return element.parentElement ? findScrollContainer(element.parentElement) : null;
    };

    const scrollContainer = findScrollContainer(containerRef.current);

    if (scrollContainer) {
      // Use the debounced handler
      scrollContainer.addEventListener('scroll', debouncedHandleScroll);

      return () => {
        scrollContainer.removeEventListener('scroll', debouncedHandleScroll);
      };
    }
  }, [showNewMessageButton]);

  // Track loading state changes and new messages
  useEffect(() => {
    // Loading just finished (was loading, now not loading)
    if (lastLoadingState && !isLoading) {
      setMessageCount(messages.length);

      // Show button if we have more than just a user message and first assistant response
      if (messages.length > messageCount && messages.length > 2) {
        setShowNewMessageButton(true);
      }
    }

    setLastLoadingState(isLoading);
  }, [isLoading, lastLoadingState, messages.length, messageCount]);

  useEffect((): void | (() => void) => {
    if (isLoading && loadingMessages.length > 0) {
      const interval = setInterval(() => {
        setLoadingMessageIndex((prev) => (prev === loadingMessages.length - 1 ? 0 : prev + 1));
      }, 10000);
      return () => clearInterval(interval);
    }
  }, [isLoading, loadingMessages.length]);

  if (messages.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center min-w-[600px] h-[calc(59vh)]">
        <div className="flex flex-col h-full w-full items-center justify-between py-6">
          <div className="flex-grow"></div>
          <div className="flex justify-content items-center align-center">
            <p className="text-3xl font-bold text-center">What can I help you with?</p>
          </div>
          <div className="flex-grow"></div>
          <div className="w-full">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-2 max-w-5xl w-full mx-auto">
              {chatWithAIGuideInfoList.map((card, index) => (
                <EmptyCardForGrid key={index} {...card} />
              ))}
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div
      className="flex flex-col space-y-4 relative w-full"
      ref={containerRef}
      style={{ minWidth: 0, maxWidth: '100%', overflow: 'hidden' }}
    >
      <AnimatePresence initial={true}>
        {messages.map((message, index) => (
          <motion.div
            key={index}
            variants={messageVariants}
            initial="initial"
            animate="animate"
            exit="exit"
          >
            {message.role === MessageRole.USER && (
              <Message
                message={message}
                showCopyButton={showCopyButton}
                showTimestamps={showTimestamps}
                showAssistantBubble={showAssistantBubble}
              />
            )}

            {message.role === MessageRole.ASSISTANT && (
              <>
                {/* Show assistant text when there are no tool calls or when there's content */}
                {(!message.tool_calls || message.tool_calls.length === 0 || message.content) && (
                  <Message
                    message={message}
                    showCopyButton={showCopyButton}
                    showTimestamps={showTimestamps}
                    showAssistantBubble={showAssistantBubble}
                  />
                )}

                {/* Show tool calls if they exist */}
                {message.tool_calls && message.tool_calls.length > 0 && showToolCalls && (
                  <div className="mt-2">
                    <ToolCallMessage tool_calls={message.tool_calls as any} />
                  </div>
                )}

                {/* Show generated code inline for Giga employees */}
                {showToolCalls && <InlineGeneratedCode message={message} />}
              </>
            )}

            {/* Show variable store for assistant messages */}
            {message.role === MessageRole.ASSISTANT && showToolCalls && (
              <VariableStoreMessage message={message} />
            )}

            {message.role === MessageRole.TOOL && message.tool_call_id && showToolCalls && (
              <ToolResponseMessage content={message.content} tool_call_id={message.tool_call_id} />
            )}
          </motion.div>
        ))}
        {isLoading && (
          <motion.div
            key="loading"
            variants={messageVariants}
            initial="initial"
            animate="animate"
            exit="exit"
          >
            <Message
              message={{
                role: MessageRole.ASSISTANT,
                content: 'Thinking...' + ' ',
              }}
              showLoadingDots
              showCopyButton={false}
              showAssistantBubble={showAssistantBubble}
            />
          </motion.div>
        )}
      </AnimatePresence>
      <div ref={messagesEndRef} />

      {showNewMessageButton && (
        <div className="sticky bottom-4 flex justify-center z-10">
          <button
            onClick={scrollToBottom}
            className="flex items-center gap-2 px-4 py-2 rounded-full transition-all text-secondary"
            style={{
              background: 'var(--atlas-panel-bg)',
              boxShadow: 'var(--atlas-panel-shadow)',
            }}
          >
            <span className="text-sm">View new message</span>
            <ChevronDown size={16} className="text-secondary" />
          </button>
        </div>
      )}
    </div>
  );
};

const LoadingEllipsis = () => {
  return (
    <span className="inline-flex">
      <motion.span
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.5, repeat: Infinity, repeatType: 'reverse' }}
      >
        .
      </motion.span>
      <motion.span
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{
          duration: 0.5,
          repeat: Infinity,
          repeatType: 'reverse',
          delay: 0.2,
        }}
      >
        .
      </motion.span>
      <motion.span
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{
          duration: 0.5,
          repeat: Infinity,
          repeatType: 'reverse',
          delay: 0.4,
        }}
      >
        .
      </motion.span>
    </span>
  );
};

const Message = ({
  message,
  showLoadingDots,
  showCopyButton = false,
  showTimestamps = true,
  showAssistantBubble = true,
}: {
  message: OpenAIMessage;
  showLoadingDots?: boolean;
  showCopyButton?: boolean;
  showTimestamps?: boolean;
  showAssistantBubble?: boolean;
}) => {
  const isUser = message.role === 'user';
  const [isCopied, setIsCopied] = useState(false);
  const [isDisabled, setIsDisabled] = useState(false);

  const handleCopy = () => {
    if (message.content && !isCopied) {
      const textContent = openAIMessageContentToString(message.content);
      navigator.clipboard.writeText(textContent);
      setIsCopied(true);

      // Reset copied state after 1 second
      setTimeout(() => setIsCopied(false), 3000);
    }
  };

  return (
    <div className="flex flex-col gap-1 mt-2 group/message">
      <div className={cn('flex items-start gap-2', isUser && 'flex-row-reverse')}>
        <div
          className={cn(
            'text-sm relative',
            isUser && 'bg-brand text-white dark:text-black px-4 py-2 rounded-xl rounded-br-none',
            !isUser &&
              showAssistantBubble &&
              'bg-background-color text-primary px-4 py-2 rounded-xl rounded-bl-none border border-border/60',
            !isUser && !showAssistantBubble && 'text-primary',
          )}
        >
          <div className="flex items-start justify-end">
            <div className="flex-grow">
              {renderContent(message.content)}
              {showLoadingDots && <LoadingEllipsis />}
            </div>
          </div>
        </div>
      </div>
      {!isUser && showCopyButton && message.content && (
        <div className="flex items-center gap-2">
          <button
            onClick={handleCopy}
            disabled={isCopied}
            className={cn(
              'inline-flex items-center transition-colors',
              isCopied ? 'text-green-500' : 'text-secondary hover:text-primary',
            )}
          >
            {isCopied ? <CheckIcon size={14} /> : <Copy size={14} />}
          </button>
          {showTimestamps && message.timestamp && (
            <span className="text-[11px] text-secondary/70 opacity-0 group-hover/message:opacity-100 transition-opacity duration-200">
              {formatDistanceToNow(message.timestamp, { addSuffix: true })}
            </span>
          )}
        </div>
      )}
      {showTimestamps && message.timestamp && isUser && (
        <div className="text-xs text-secondary/70 text-right">
          {formatDistanceToNow(message.timestamp, { addSuffix: true })}
        </div>
      )}
    </div>
  );
};

const renderContent = (content: OpenAIMessage['content']): React.ReactNode => {
  if (!content) return null;

  if (typeof content === 'string') {
    return (
      <ReactMarkdown
        components={{
          table: ({ children }) => (
            <div className={tableStyles.wrapper}>
              <table className={tableStyles.table}>{children}</table>
            </div>
          ),
          thead: ({ children }) => <thead className="bg-background">{children}</thead>,
          tbody: ({ children }) => <tbody className="bg-background">{children}</tbody>,
          th: ({ children }) => <th className={tableStyles.th}>{children}</th>,
          td: ({ children }) => <td className={tableStyles.td}>{children}</td>,
          p: ({ children }) => <p className="text-inherit first:mt-0">{children}</p>,
          ul: ({ children }) => (
            <ul className="list-disc pl-6 my-3 space-y-2 text-inherit">{children}</ul>
          ),
          ol: ({ children }) => (
            <ol className="list-decimal pl-6 my-3 space-y-2 text-inherit">{children}</ol>
          ),
          li: ({ children }) => <li className="my-1">{children}</li>,
          h1: ({ children }) => (
            <h1 className="text-2xl font-bold my-4 text-inherit">{children}</h1>
          ),
          h2: ({ children }) => (
            <h2 className="text-xl font-semibold my-3 text-inherit">{children}</h2>
          ),
          h3: ({ children }) => (
            <h3 className="text-lg font-medium my-2 text-inherit">{children}</h3>
          ),
        }}
      >
        {content}
      </ReactMarkdown>
    );
  }

  if (Array.isArray(content)) {
    return (
      <span className="break-words">
        {content.map((item: ContentItem, idx: number) => {
          if (item.type === 'text' && 'text' in item) {
            return (
              <ReactMarkdown
                key={idx}
                components={{
                  table: ({ children }) => (
                    <div className={tableStyles.wrapper}>
                      <table className={tableStyles.table}>{children}</table>
                    </div>
                  ),
                  thead: ({ children }) => <thead className="bg-background">{children}</thead>,
                  tbody: ({ children }) => <tbody className="bg-background">{children}</tbody>,
                  th: ({ children }) => <th className={tableStyles.th}>{children}</th>,
                  td: ({ children }) => <td className={tableStyles.td}>{children}</td>,
                  p: ({ children }) => <p className="text-inherit first:mt-0">{children}</p>,
                  ul: ({ children }) => (
                    <ul className="list-disc pl-6 my-3 space-y-2 text-inherit">{children}</ul>
                  ),
                  ol: ({ children }) => (
                    <ol className="list-decimal pl-6 my-3 space-y-2 text-inherit">{children}</ol>
                  ),
                  li: ({ children }) => <li className="my-1">{children}</li>,
                  h1: ({ children }) => (
                    <h1 className="text-2xl font-bold my-4 text-inherit">{children}</h1>
                  ),
                  h2: ({ children }) => (
                    <h2 className="text-xl font-semibold my-3 text-inherit">{children}</h2>
                  ),
                  h3: ({ children }) => (
                    <h3 className="text-lg font-medium my-2 text-inherit">{children}</h3>
                  ),
                }}
              >
                {(item as TextInput).text}
              </ReactMarkdown>
            );
          }
          if (item.type === 'image_url' && 'image_url' in item) {
            // Better alt text for base64 chart images
            let altText = 'Message image';
            const url = (item as ImageInput).image_url.url;
            if (url.startsWith('data:image/')) {
              altText = 'Generated chart visualization';
            }

            return (
              <img
                key={idx}
                src={url}
                alt={altText}
                className="max-w-full h-auto rounded-lg my-4 object-contain"
                style={{ maxHeight: '500px', maxWidth: '100%' }}
              />
            );
          }
          return null;
        })}
      </span>
    );
  }

  return null;
};
