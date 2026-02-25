import { MarkdownRenderer } from '../../chat-window/components/chat-history';
import {
  OpenAIMessage,
  ContentItem,
  ToolCall,
  ToolLogs,
  LogLine,
} from '@/app/(dashboard)/agents/types';
import { formatDuration } from '@/app/(dashboard)/utils';
import { CodeBlock } from '@/components/ui/code-block';
import { motion, AnimatePresence } from 'framer-motion';
import { Database, FileDigit, Wrench, ChevronDown, ChevronUp, Globe, Info } from 'lucide-react';
import Image from 'next/image';
import React, { useEffect, useRef, useState } from 'react';
import { translateText, explainReasoning } from '@/app/(dashboard)/tickets/actions';
import { ExplainReasoningResponse } from '@/app/(dashboard)/tickets/types';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { Button } from '@/components/ui/button';
import { francAll } from 'franc';
import { translatableLangugages } from '@/lists/tickets/translatableLanguages';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { Badge } from '@/components/ui/badge';
import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import { ScenarioInjectionMessage } from '@/app/(dashboard)/tickets/components/tickets-table/components/ticket-sheet/scenario-injection-display';

interface MessageListProps {
  messages: OpenAIMessage[];
  onTimeClick?: (timeMs: number) => void;
  isShowTimestamp?: boolean;
  isTyping?: boolean;
  isEnableTranslations?: boolean;
  isLive?: boolean;
}

const messageVariants = {
  initial: {
    opacity: 0,
    y: 20,
    scale: 0.95,
  },
  animate: {
    opacity: 1,
    y: 0,
    scale: 1,
    transition: {
      duration: 0.3,
      ease: 'easeOut',
    },
  },
  exit: {
    opacity: 0,
    scale: 0.95,
    transition: {
      duration: 0.2,
    },
  },
};

// Typing indicator with letter shine animation
const TypingIndicator = () => {
  return (
    <div className="flex justify-start">
      <div className="max-w-[80%]">
        <div className="rounded-lg py-2 px-4 bg-zinc-100 dark:bg-zinc-800 whitespace-pre-wrap break-words">
          <motion.span
            className="inline-block bg-gradient-to-r from-zinc-400 via-zinc-800 to-zinc-400 dark:from-zinc-400 dark:via-white dark:to-zinc-400 bg-clip-text text-transparent text-sm bg-[length:200%_100%]"
            animate={{ backgroundPosition: ['200% 0%', '-200% 0%'] }}
            transition={{ repeat: Infinity, duration: 3, ease: 'linear' }}
          >
            Thinking...
          </motion.span>
        </div>
      </div>
    </div>
  );
};

const UserMessage = ({
  content,
  startTime,
  onTimeClick,
  isShowTimestamp,
}: {
  content: string | ContentItem[] | null;
  startTime?: number | null;
  onTimeClick?: (time: number) => void;
  isShowTimestamp?: boolean;
}) => {
  if (!content) return null;

  return (
    <div className="flex justify-end">
      <div className="max-w-[80%]">
        <MessageContent content={content} />
        <div className="flex justify-end gap-2 mt-1">
          {startTime !== undefined &&
            startTime !== null &&
            isShowTimestamp &&
            (onTimeClick ? (
              <button
                onClick={() => onTimeClick(startTime)}
                className="text-xs text-secondary hover:text-primary cursor-pointer text-right"
              >
                {formatDuration(Math.floor(startTime / 1000))}
              </button>
            ) : (
              <span className="text-xs text-secondary block text-right">
                {formatDuration(Math.floor(startTime / 1000))}
              </span>
            ))}
        </div>
      </div>
    </div>
  );
};

const AssistantMessage = ({
  content,
  startTime,
  onTimeClick,
  isShowTimestamp,
  messageIndex,
  onExplainClick,
  allMessages,
}: {
  content: string | ContentItem[] | null;
  startTime?: number | null;
  onTimeClick?: (time: number) => void;
  isShowTimestamp?: boolean;
  messageIndex?: number;
  onExplainClick?: (messageIndex: number) => void;
  allMessages?: OpenAIMessage[];
}) => {
  // Calculate backend index by excluding synthetic messages (initialization_code, post_conversation_code)
  const backendIndex = React.useMemo(() => {
    if (!allMessages || messageIndex === undefined) return messageIndex;

    let count = 0;
    for (let i = 0; i < messageIndex; i++) {
      const msg = allMessages[i];
      // Skip synthetic messages that aren't stored in ES
      const isSynthetic =
        msg.ui_meta?.synthetic === true ||
        msg.ui_meta?.log_type === 'initialization_code' ||
        msg.ui_meta?.log_type === 'post_conversation_code';
      if (!isSynthetic) {
        count++;
      }
    }
    return count;
  }, [allMessages, messageIndex]);
  const TimeDisplay = () =>
    startTime !== undefined &&
    startTime !== null &&
    isShowTimestamp &&
    (onTimeClick ? (
      <button
        onClick={() => onTimeClick(startTime)}
        className="text-xs text-secondary hover:text-primary mt-1 cursor-pointer text-left"
      >
        {formatDuration(Math.floor(startTime / 1000))}
      </button>
    ) : (
      <span className="text-xs text-secondary mt-1 block text-left">
        {formatDuration(Math.floor(startTime / 1000))}
      </span>
    ));

  if (Array.isArray(content)) {
    for (const item of content) {
      if (item.type === 'text' && item?.text?.trim() !== '') {
        return (
          <div className="flex justify-start">
            <div className="max-w-[80%]">
              <div className="rounded-lg py-2 px-3 bg-zinc-100 dark:bg-zinc-800 text-primary whitespace-pre-wrap break-words border border-border/30">
                <MarkdownRenderer content={item.text} />
              </div>
              <div className="flex items-center gap-2 mt-1">
                <TimeDisplay />
                {backendIndex !== undefined && onExplainClick && (
                  <button
                    onClick={() => onExplainClick(backendIndex)}
                    className="text-xs text-secondary hover:text-primary transition-colors flex items-center gap-1"
                    title="Explain reasoning"
                  >
                    <Info className="w-3 h-3" />
                    Why?
                  </button>
                )}
              </div>
            </div>
          </div>
        );
      }
    }
    return null;
  }

  return (
    <div className="flex justify-start">
      <div className="max-w-[80%]">
        <div className="rounded-lg py-2 px-3 bg-zinc-100 dark:bg-zinc-800 text-primary whitespace-pre-wrap break-words border border-border/30">
          <MarkdownRenderer content={content as string} />
        </div>
        <div className="flex items-center gap-2 mt-1">
          <TimeDisplay />
          {backendIndex !== undefined && onExplainClick && (
            <button
              onClick={() => onExplainClick(backendIndex)}
              className="text-xs text-secondary hover:text-primary transition-colors flex items-center gap-1"
              title="Explain reasoning"
            >
              <Info className="w-3 h-3" />
              Why?
            </button>
          )}
        </div>
      </div>
    </div>
  );
};

export const ToolCallMessage = ({ tool_calls }: { tool_calls: ToolCall[] }) => {
  // Stores the collapsed state of each tool call
  const [collapsedState, setCollapsedState] = useState<Record<number, boolean>>(
    // Initialize all tool calls as collapsed by default
    Object.fromEntries(tool_calls.map((_, index) => [index, true])),
  );

  function toggleCollapsed(index: number) {
    setCollapsedState((prev) => ({
      ...prev,
      [index]: !prev[index],
    }));
  }

  return (
    <div className="flex justify-start w-full max-w-[80%]">
      <div className="w-full">
        {tool_calls.map((tool_call, index) => {
          const isCollapsed = collapsedState[index] || false;

          return (
            <div
              key={index}
              className="rounded-lg py-2 px-3 my-2 bg-indigo-50 dark:bg-indigo-900/40 border border-indigo-200 dark:border-indigo-700/30 text-primary w-full"
            >
              <div
                className="flex items-center justify-between text-indigo-700 dark:text-indigo-300 text-sm cursor-pointer hover:text-indigo-800 dark:hover:text-indigo-100 transition-colors"
                onClick={() => toggleCollapsed(index)}
              >
                <div className="flex items-center gap-2">
                  <Wrench className="w-4 h-4" />
                  <span className="font-medium">{tool_call.function.name}</span>
                </div>
                <div className="text-indigo-700 dark:text-indigo-300">
                  {isCollapsed ? (
                    <ChevronDown className="w-4 h-4" />
                  ) : (
                    <ChevronUp className="w-4 h-4" />
                  )}
                </div>
              </div>

              <AnimatePresence initial={false}>
                {!isCollapsed && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.2 }}
                    className="w-full overflow-hidden"
                  >
                    {tool_call.function.arguments && (
                      <div className="mb-1 pt-4 w-full">
                        <div className="text-xs text-indigo-700 dark:text-indigo-300 mb-1">
                          Arguments:
                        </div>
                        <div className="w-full">
                          <CodeBlock
                            language="json-schema"
                            content={tool_call.function.arguments}
                            className="text-xs bg-white/60 dark:bg-black/20 rounded p-2 overflow-x-auto break-words whitespace-pre-wrap w-full"
                          />
                        </div>
                      </div>
                    )}
                    <div className="text-xs text-indigo-700 dark:text-indigo-300 mt-1">
                      Tool ID: {tool_call.id}
                    </div>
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

// Helper to render a single log line with colour coding
const renderLogLine = (entry: string | LogLine, index: number) => {
  const isObj = typeof entry === 'object' && entry !== null && (entry as LogLine).msg !== undefined;
  const level = isObj ? (entry as LogLine).level : 'INFO';
  const msg = isObj ? (entry as LogLine).msg : (entry as string);

  const colourMap: Record<string, string> = {
    DEBUG: 'text-secondary',
    INFO: 'text-secondary',
    WARNING: 'text-yellow-200',
    ERROR: 'text-red-400',
    CRITICAL: 'text-red-500',
  };

  const colour = colourMap[level] || 'text-secondary';

  return (
    <div key={index} className={`flex items-start gap-2 ${colour}`}>
      <span className="text-xs font-mono select-none mt-0.5 min-w-[20px]">
        {String(index + 1).padStart(2, '0')}
      </span>
      <div className="flex-1 text-xs font-mono leading-relaxed break-all">{msg}</div>
    </div>
  );
};

// Component for console output/logs display
const ConsoleOutput = ({ logs, showLogs }: { logs: ToolLogs; showLogs: boolean }) => {
  return (
    <AnimatePresence initial={false}>
      {showLogs && (
        <motion.div
          initial={{ height: 0, opacity: 0 }}
          animate={{ height: 'auto', opacity: 1 }}
          exit={{ height: 0, opacity: 0 }}
          transition={{ duration: 0.2 }}
          className="overflow-hidden"
        >
          <div className="mt-2 rounded-md bg-emerald-50 dark:bg-black/30 border border-emerald-200 dark:border-emerald-800/20 overflow-hidden">
            <div className="max-h-40 overflow-y-auto">
              <div className="p-2 space-y-3">
                {logs.logs.map((entry, idx) => renderLogLine(entry, idx))}
              </div>
            </div>
          </div>
          {logs.duration_ms && (
            <div className="text-xs text-emerald-700 dark:text-emerald-500 mt-1">
              Execution time: {logs.duration_ms}ms
            </div>
          )}
        </motion.div>
      )}
    </AnimatePresence>
  );
};

export const ToolResponseMessage = ({
  content,
  tool_call_id,
  logs,
  ui_meta,
}: {
  content: string | ContentItem[] | null;
  tool_call_id: string;
  logs?: ToolLogs | null;
  ui_meta?: OpenAIMessage['ui_meta'];
}) => {
  const [isCollapsed, setIsCollapsed] = useState(true);
  const isInitialization =
    ui_meta?.log_type === 'initialization_code' || tool_call_id === 'initialization_code';
  const isPostConversation =
    ui_meta?.log_type === 'post_conversation_code' || tool_call_id === 'post_conversation_code';
  const isSms = ui_meta?.log_type === 'send_sms';
  const isSynthetic = ui_meta?.synthetic === true;

  // State to toggle console logs visibility for non-initialization/post-conversation tool responses
  const [showLogs, setShowLogs] = useState(isInitialization || isPostConversation);

  function toggleCollapsed() {
    setIsCollapsed((prev) => !prev);
  }

  function toggleLogs() {
    // For initialization code and post-conversation code we always show logs – no toggle
    if (isInitialization || isPostConversation) return;
    setShowLogs((prev) => !prev);
  }

  let formattedContent: string | React.ReactNode = null;

  if (Array.isArray(content)) {
    for (const item of content) {
      if (item.type === 'text') {
        try {
          // Try to parse as JSON
          const parsed = JSON.parse(item.text);
          formattedContent = (
            <CodeBlock
              language="json-schema"
              content={JSON.stringify(parsed, null, 2)}
              className="text-xs bg-white/60 dark:bg-black/20 rounded p-2 overflow-x-auto break-words whitespace-pre-wrap w-full"
            />
          );
        } catch (e) {
          // If not JSON, use as regular text
          formattedContent = (
            <CodeBlock
              language="json"
              content={item.text}
              className="text-xs bg-white/60 dark:bg-black/20 rounded p-2 overflow-x-auto break-words whitespace-pre-wrap w-full"
            />
          );
        }
      }
    }
  } else if (typeof content === 'string') {
    try {
      // Try to parse as JSON
      const parsed = JSON.parse(content);
      formattedContent = (
        <CodeBlock
          language="json-schema"
          content={JSON.stringify(parsed, null, 2)}
          className="text-xs bg-white/60 dark:bg-black/20 rounded p-2 overflow-x-auto break-words whitespace-pre-wrap w-full"
        />
      );
    } catch (e) {
      // If not JSON, use as regular text
      formattedContent = (
        <CodeBlock
          language="json"
          content={content}
          className="text-xs bg-white/60 dark:bg-black/20 rounded p-2 overflow-x-auto break-words whitespace-pre-wrap w-full"
        />
      );
    }
  }

  const hasLogs = logs && logs?.logs?.length > 0;

  return (
    <div className={`flex justify-start w-full ${isSynthetic ? '' : 'max-w-[80%]'} pb-3`}>
      <div className="w-full">
        <div className="rounded-lg py-2 px-3 bg-emerald-50 dark:bg-emerald-900/40 border border-emerald-200 dark:border-emerald-700/30 text-primary w-full">
          <div
            className="flex items-center justify-between text-emerald-700 dark:text-emerald-300 text-sm cursor-pointer hover:text-emerald-800 dark:hover:text-emerald-100 transition-colors"
            onClick={toggleCollapsed}
          >
            <div className="flex items-center gap-2">
              <FileDigit className="w-4 h-4" />
              <span className="font-medium">
                {isInitialization
                  ? 'Initialization code'
                  : isPostConversation
                    ? 'Post-conversation code'
                    : isSms
                      ? 'SMS'
                      : 'Tool Response'}
              </span>
              {hasLogs && (
                <span className="text-xs bg-emerald-100 dark:bg-emerald-800/40 border border-emerald-200 dark:border-emerald-600/30 px-1.5 py-0.5 rounded-full">
                  {logs.logs.length} log
                  {logs.logs.length !== 1 ? 's' : ''}
                </span>
              )}
            </div>
            <div className="text-emerald-700 dark:text-emerald-300">
              {isCollapsed ? (
                <ChevronDown className="w-4 h-4" />
              ) : (
                <ChevronUp className="w-4 h-4" />
              )}
            </div>
          </div>

          <AnimatePresence initial={false}>
            {!isCollapsed && (
              <motion.div
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: 'auto', opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                transition={{ duration: 0.2 }}
                className="mt-2 overflow-hidden"
              >
                <div className="w-full">
                  {isInitialization || isPostConversation ? (
                    hasLogs ? (
                      <ConsoleOutput logs={logs!} showLogs={true} />
                    ) : (
                      <p className="text-xs text-secondary">No logs captured.</p>
                    )
                  ) : (
                    formattedContent
                  )}
                </div>

                {/* Logs toggle button */}
                {!(isInitialization || isPostConversation) && hasLogs && (
                  <div className="mt-3 pt-3 border-t border-emerald-200 dark:border-emerald-500/20">
                    <button
                      onClick={toggleLogs}
                      className="flex items-center gap-2 text-xs text-emerald-700 dark:text-emerald-400 hover:text-emerald-800 dark:hover:text-emerald-300 transition-colors"
                    >
                      <div className="flex items-center gap-1">
                        <div className="w-1 h-1 bg-yellow-500/80 rounded-full" />
                        <div className="w-1 h-1 bg-orange-500/80 rounded-full" />
                        <div className="w-1 h-1 bg-red-500/80 rounded-full" />
                      </div>
                      <span>{showLogs ? 'Hide' : 'Show'} Console Output</span>
                      {showLogs ? (
                        <ChevronUp className="w-3 h-3" />
                      ) : (
                        <ChevronDown className="w-3 h-3" />
                      )}
                    </button>

                    {/* Logs content - using the extracted component */}
                    <ConsoleOutput logs={logs} showLogs={showLogs} />
                  </div>
                )}

                {!(isInitialization || isPostConversation) && (
                  <div className="text-xs text-emerald-700 dark:text-emerald-300 mt-2">
                    Response for tool ID: {tool_call_id}
                  </div>
                )}
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
};

export const VariableStoreMessage = ({ message }: { message: OpenAIMessage }) => {
  const [isCollapsed, setIsCollapsed] = useState(true);

  // Extract variable store from message
  const variableStore: Record<string, unknown> | null = (message as any)?.variable_store;

  // Don't render if no variable store or empty object
  if (
    !variableStore ||
    typeof variableStore !== 'object' ||
    Object.keys(variableStore).length === 0
  ) {
    return null;
  }

  function toggleCollapsed() {
    setIsCollapsed((prev) => !prev);
  }

  const keyCount = Object.keys(variableStore).length;

  return (
    <div className="flex justify-start w-full max-w-[80%] pb-3">
      <div className="w-full">
        <div className="rounded-lg py-2 px-3 bg-blue-50 dark:bg-blue-900/40 border border-blue-200 dark:border-blue-700/30 text-primary w-full">
          <div
            className="flex items-center justify-between text-blue-700 dark:text-blue-300 text-sm cursor-pointer hover:text-blue-800 dark:hover:text-blue-100 transition-colors"
            onClick={toggleCollapsed}
          >
            <div className="flex items-center gap-2">
              <Database className="w-4 h-4" />
              <span className="font-medium">Variable Store</span>
              <span className="text-xs bg-blue-100 dark:bg-blue-800/40 border border-blue-200 dark:border-blue-600/30 px-1.5 py-0.5 rounded-full">
                {keyCount} key{keyCount !== 1 ? 's' : ''}
              </span>
            </div>
            <div className="text-blue-700 dark:text-blue-300">
              {isCollapsed ? (
                <ChevronDown className="w-4 h-4" />
              ) : (
                <ChevronUp className="w-4 h-4" />
              )}
            </div>
          </div>

          <AnimatePresence initial={false}>
            {!isCollapsed && (
              <motion.div
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: 'auto', opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                transition={{ duration: 0.2 }}
                className="mt-2 overflow-hidden"
              >
                <div className="w-full">
                  <pre className="text-xs bg-white/60 dark:bg-black/20 rounded p-2 overflow-x-auto break-words whitespace-pre-wrap w-full text-primary font-mono">
                    {JSON.stringify(variableStore, null, 2)}
                  </pre>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
};

export const RAGCallMessage = ({ sources }: { sources: { source: string; title: string }[] }) => {
  const [isCollapsed, setIsCollapsed] = useState(true);

  function toggleCollapsed() {
    setIsCollapsed((prev) => !prev);
  }

  return (
    <div className="flex justify-start w-full max-w-[80%]">
      <div className="w-full">
        <div className="rounded-lg py-2 px-3 my-2 bg-indigo-50 dark:bg-indigo-900/40 border border-indigo-200 dark:border-indigo-700/30 text-primary w-full">
          <div
            className="flex items-center justify-between text-indigo-700 dark:text-indigo-300 text-sm cursor-pointer hover:text-indigo-800 dark:hover:text-indigo-100 transition-colors"
            onClick={toggleCollapsed}
          >
            <div className="flex items-center gap-2">
              <Globe className="w-4 h-4" />
              <span className="font-medium">Sources</span>
              <span className="text-xs bg-indigo-100 dark:bg-indigo-800/40 border border-indigo-200 dark:border-indigo-600/30 px-1.5 py-0.5 rounded-full">
                {sources.length} source{sources.length !== 1 ? 's' : ''}
              </span>
            </div>
            <div className="text-indigo-700 dark:text-indigo-300">
              {isCollapsed ? (
                <ChevronDown className="w-4 h-4" />
              ) : (
                <ChevronUp className="w-4 h-4" />
              )}
            </div>
          </div>

          <AnimatePresence initial={false}>
            {!isCollapsed && (
              <motion.div
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: 'auto', opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                transition={{ duration: 0.2 }}
                className="w-full overflow-hidden"
              >
                <div className="mt-2 space-y-2">
                  {sources.map((source, index) => {
                    const hasLink = source.source != null && String(source.source).trim() !== '';
                    const content = (
                      <>
                        <span className="text-indigo-700 dark:text-indigo-300">•</span>
                        <span className={hasLink ? 'group-hover:underline' : ''}>
                          {source.title}
                        </span>
                      </>
                    );
                    return hasLink ? (
                      <a
                        key={index}
                        href={source.source}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex items-start gap-2 text-sm text-indigo-700 dark:text-indigo-300 hover:text-indigo-800 dark:hover:text-indigo-100 transition-colors group"
                      >
                        {content}
                      </a>
                    ) : (
                      <div
                        key={index}
                        className="flex items-start gap-2 text-sm text-indigo-700 dark:text-indigo-300"
                      >
                        {content}
                      </div>
                    );
                  })}
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
};

export const MessageList = ({
  messages,
  onTimeClick,
  isShowTimestamp,
  isEnableTranslations,
  isLive,
  isTyping = false,
  ticketId,
  ticketMedium,
}: MessageListProps & { ticketId?: string; ticketMedium?: string }) => {
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const messagesContainerRef = useRef<HTMLDivElement>(null);
  const [userHasScrolled, setUserHasScrolled] = useState(false);
  const [isTranslating, setIsTranslating] = useState(false);
  const [showTranslation, setShowTranslation] = useState(false);
  const [translatedMessages, setTranslatedMessages] = useState<OpenAIMessage[]>([]);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [hasNonEnglishContent, setHasNonEnglishContent] = useState(false);
  const [detectedLanguage, setDetectedLanguage] = useState<string | null>(null);
  const [explanationData, setExplanationData] = useState<ExplainReasoningResponse | null>(null);
  const [isExplaining, setIsExplaining] = useState(false);
  const [showExplanationDialog, setShowExplanationDialog] = useState(false);
  const explanationCacheRef = useRef<Map<string, ExplainReasoningResponse>>(new Map());
  const currentRequestRef = useRef<number | null>(null);
  const isInGiga = useIsUserInGiga();

  // Track if user is near bottom to determine scroll behavior
  const isNearBottom = () => {
    const container = messagesContainerRef.current;
    if (!container) return true;

    const threshold = 100; // pixels from bottom to consider "near bottom"
    const position = container.scrollHeight - container.scrollTop - container.clientHeight;
    return position < threshold;
  };

  // Handle scroll events
  const handleScroll = () => {
    if (isLive) {
      // User has scrolled up if not near bottom
      if (!isNearBottom()) {
        setUserHasScrolled(true);
      } else {
        setUserHasScrolled(false);
      }
    }
  };

  const handleExplainClick = async (messageIndex: number) => {
    if (!ticketId || !ticketMedium || !accessToken) return;

    // Check cache first
    const cacheKey = `${ticketId}-${messageIndex}`;
    const cached = explanationCacheRef.current.get(cacheKey);

    if (cached) {
      setExplanationData(cached);
      setShowExplanationDialog(true);
      return;
    }

    // Track this request to prevent race conditions
    currentRequestRef.current = messageIndex;

    setIsExplaining(true);
    setShowExplanationDialog(true);

    try {
      const data = await explainReasoning(accessToken, {
        ticket_id: ticketId,
        message_index: messageIndex,
        ticket_medium: ticketMedium,
      });

      // Only update if this is still the current request
      if (currentRequestRef.current === messageIndex) {
        explanationCacheRef.current.set(cacheKey, data);
        setExplanationData(data);
        setIsExplaining(false);
      }
    } catch (error) {
      // Only update if this is still the current request
      if (currentRequestRef.current === messageIndex) {
        console.error('Error explaining reasoning:', error);
        setExplanationData({
          user_summary: '',
          general_explanation: 'Failed to generate explanation. Please try again.',
          policy_references: [],
          message_content: '',
        });
        setIsExplaining(false);
      }
    }
  };

  const handleTranslateAll = async () => {
    if (showTranslation) {
      setShowTranslation(false);
      return;
    }

    setIsTranslating(true);
    try {
      // Filter out messages that don't need translation (like tool calls)
      const messagesToTranslate = messages.filter(
        (msg) => msg.content && (typeof msg.content === 'string' || Array.isArray(msg.content)),
      );

      // Send all messages at once for translation
      const response = await translateText(accessToken || '', messagesToTranslate);

      // Update translated messages while preserving the original structure
      if (response.messages) {
        // Create a map of translated messages for easy lookup
        const translatedMap = new Map(response.messages.map((msg, index) => [index, msg]));

        // Merge translated messages with original messages
        const mergedMessages = messages.map((msg, index) => {
          const translatedMsg = translatedMap.get(index);
          return translatedMsg || msg; // Use original if no translation
        });

        setTranslatedMessages(mergedMessages);
        setShowTranslation(true);
      }
    } catch (error) {
      console.error('Translation error:', error);
    } finally {
      setIsTranslating(false);
    }
  };

  // Auto-scroll to bottom when messages change, but only if user is already at bottom
  useEffect(() => {
    if (isLive && messagesEndRef.current && (!userHasScrolled || isNearBottom())) {
      messagesEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, userHasScrolled, isTyping]);

  // Function to check if text is not in English
  const detectNonEnglish = (text: string) => {
    // Skip detection for very short conversations
    if (text.length < 60) return false;

    // Get all language probabilities
    const languageProbabilities = francAll(text);

    // Find the most probable language with a confidence threshold
    const CONFIDENCE_THRESHOLD = 0.4; // Adjust this value as needed
    const mostProbable = languageProbabilities[0];

    if (mostProbable && mostProbable[1] >= CONFIDENCE_THRESHOLD) {
      const [lang, confidence] = mostProbable;

      // Only set as non-English if we're confident it's not English and not undetermined
      if (lang !== 'eng' && lang !== 'und') {
        setDetectedLanguage(lang);
        return true;
      }
    }

    setDetectedLanguage(null);
    return false;
  };

  // Check messages for non-English content
  useEffect(() => {
    const checkLanguages = () => {
      // Combine all messages into one text for better context
      const allText = messages
        .map((message) => {
          if (!message.content) return '';
          if (typeof message.content === 'string') {
            return message.content;
          }
          if (Array.isArray(message.content)) {
            return message.content
              .filter(
                (item): item is ContentItem & { type: 'text'; text: string } =>
                  item.type === 'text' && 'text' in item,
              )
              .map((item) => item.text)
              .join(' ');
          }
          return '';
        })
        .join('\n');

      // Only set true if we have substantial non-English content
      setHasNonEnglishContent(detectNonEnglish(allText));
    };

    checkLanguages();
  }, [messages]);

  const displayMessages = showTranslation ? translatedMessages : messages;

  return (
    <div
      className="h-full w-full overflow-y-auto space-y-4 pr-4 relative"
      ref={messagesContainerRef}
      onScroll={handleScroll}
    >
      <AnimatePresence initial={false}>
        {displayMessages.map((message, index) => (
          <motion.div
            key={index}
            variants={messageVariants}
            initial="initial"
            animate="animate"
            exit="exit"
          >
            {message.role === 'user' && (
              <UserMessage
                content={message.content}
                startTime={message.timestamp}
                onTimeClick={onTimeClick}
                isShowTimestamp={isShowTimestamp}
              />
            )}
            {message.role === 'assistant' && (
              <>
                {(!message.tool_calls || message.tool_calls.length === 0) && (
                  <AssistantMessage
                    content={message.content}
                    startTime={message.timestamp}
                    onTimeClick={onTimeClick}
                    isShowTimestamp={isShowTimestamp}
                    messageIndex={index}
                    // Only enable explanation when we have ticket context
                    onExplainClick={
                      !isLive && ticketId && ticketMedium ? handleExplainClick : undefined
                    }
                    allMessages={displayMessages}
                  />
                )}
                {message.tool_calls && <ToolCallMessage tool_calls={message.tool_calls} />}
                {message.sources && message.sources.length > 0 && (
                  <RAGCallMessage sources={message.sources} />
                )}
                {/* Show injected scenarios - Giga only */}
                {isInGiga &&
                  message.injected_scenario_ids &&
                  message.injected_scenario_ids.length > 0 && (
                    <ScenarioInjectionMessage
                      scenario_ids={message.injected_scenario_ids}
                      turn_index={index}
                    />
                  )}
              </>
            )}
            {message.role === 'tool' && message.tool_call_id && (
              <ToolResponseMessage
                content={message.content}
                tool_call_id={message.tool_call_id}
                logs={message.logs}
                ui_meta={message.ui_meta}
              />
            )}
            {message.role === 'system' && (
              <div className="flex justify-start w-full">
                <div className="flex flex-col items-start max-w-[90%]">
                  <div className="text-xs text-blue-600 dark:text-blue-400 mb-2 font-medium flex items-center gap-2">
                    <div className="w-2 h-2 bg-blue-600 dark:bg-blue-400 rounded-full"></div>
                    Initialization Values
                  </div>
                  <div className="bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-500/30 rounded-lg p-4 text-sm w-full">
                    <pre className="text-xs text-blue-900 dark:text-blue-100 whitespace-pre-wrap break-words font-mono">
                      {typeof message.content === 'string'
                        ? message.content
                        : Array.isArray(message.content)
                          ? message.content
                              .map((item) => (item.type === 'text' ? item.text : ''))
                              .join('')
                          : ''}
                    </pre>
                  </div>
                </div>
              </div>
            )}
          </motion.div>
        ))}

        {isTyping && (
          <motion.div variants={messageVariants} initial="initial" animate="animate" exit="exit">
            <TypingIndicator />
          </motion.div>
        )}
      </AnimatePresence>
      <div ref={messagesEndRef} />

      {/* Explanation Dialog */}
      <Dialog open={showExplanationDialog} onOpenChange={setShowExplanationDialog}>
        <DialogContent className="max-w-2xl max-h-[70vh]">
          <ScrollArea className="max-h-[50vh] pr-4">
            {isExplaining ? (
              <div className="flex items-center justify-center py-8">
                <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
                <span className="ml-3">Analyzing...</span>
              </div>
            ) : explanationData ? (
              <div className="space-y-5">
                <div>
                  <div className="text-[12px] uppercase tracking-wide text-secondary">
                    User Summary
                  </div>
                  <div className="mt-1 text-primary leading-6">{explanationData.user_summary}</div>
                </div>
                <div className="p-4 bg-background-secondary/80 rounded-md text-sm border-l-4 border-blue-500 w-full">
                  <div className="text-xs text-secondary mb-2">Agent said:</div>
                  <div className="font-medium text-primary">{explanationData.message_content}</div>
                </div>
                {/* Why header */}
                <div>
                  <div className="text-[16px] leading-7 font-medium text-primary">Why?</div>
                  <div className="text-[14px] leading-5 italic text-secondary">
                    Understanding the agent's reasoning
                  </div>
                  <div className="my-3 h-px w-full bg-border/60" />
                </div>

                {!!explanationData.general_explanation?.trim() && (
                  <div>
                    <div className="text-[12px] uppercase tracking-wide text-secondary">
                      Explanation
                    </div>
                    <div className="mt-1 text-primary leading-6">
                      <MarkdownRenderer content={explanationData.general_explanation} compact />
                    </div>
                  </div>
                )}

                {explanationData.policy_references &&
                  explanationData.policy_references.length > 0 && (
                    <div className="space-y-4">
                      {explanationData.policy_references.map((ref, idx) => (
                        <div
                          key={idx}
                          className="rounded-md border border-border/60 p-3 bg-background-secondary/70"
                        >
                          <div className="flex items-center gap-2 mb-2">
                            {ref.policy_name && (
                              <Badge variant="secondary" className="text-xs">
                                {ref.policy_name}
                              </Badge>
                            )}
                            {ref.policy_name && ref.relevant_policy_excerpt && (
                              <TooltipProvider delayDuration={300}>
                                <Tooltip>
                                  <TooltipTrigger asChild>
                                    <span className="inline-flex">
                                      <Popover>
                                        <PopoverTrigger asChild>
                                          <Button
                                            variant="ghost"
                                            size="sm"
                                            className="h-5 px-2 text-xs text-indigo-700 dark:text-indigo-300 hover:text-indigo-800 dark:hover:text-indigo-100"
                                            aria-label="View policy reference"
                                          >
                                            <Info className="w-3 h-3 mr-1" />
                                            Reference
                                          </Button>
                                        </PopoverTrigger>
                                        <PopoverContent
                                          className="p-0 w-[420px]"
                                          onWheelCapture={(e) => e.stopPropagation()}
                                          onTouchMoveCapture={(e) => e.stopPropagation()}
                                        >
                                          <div className="p-0 bg-background-secondary text-primary border border-border/60 rounded-lg">
                                            <div className="max-h-[300px] overflow-y-auto overscroll-contain p-4 pr-2">
                                              <MarkdownRenderer
                                                content={ref.relevant_policy_excerpt}
                                                compact
                                              />
                                            </div>
                                          </div>
                                        </PopoverContent>
                                      </Popover>
                                    </span>
                                  </TooltipTrigger>
                                  <TooltipContent
                                    side="top"
                                    align="center"
                                    className="px-3 py-1.5 text-xs"
                                  >
                                    View policy reference
                                  </TooltipContent>
                                </Tooltip>
                              </TooltipProvider>
                            )}
                          </div>
                          {ref.explanation && (
                            <div className="text-primary leading-6">
                              <MarkdownRenderer content={ref.explanation} compact />
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
              </div>
            ) : null}
          </ScrollArea>
        </DialogContent>
      </Dialog>

      {isEnableTranslations &&
        hasNonEnglishContent &&
        detectedLanguage &&
        translatableLangugages.includes(detectedLanguage) && (
          <div>
            <div className="pb-12" />
            <div className="fixed w-[600px] bottom-0 right-0 flex justify-center p-4 bg-background/80 backdrop-blur-sm border-t">
              <Button
                variant="outline"
                size="sm"
                onClick={handleTranslateAll}
                disabled={isTranslating}
                className="text-xs flex items-center gap-1 w-full max-w-md"
              >
                <Globe className="w-3 h-3" />
                {isTranslating
                  ? 'Translating...'
                  : showTranslation
                    ? 'Show Original'
                    : `Translate to English`}
              </Button>
            </div>
          </div>
        )}
    </div>
  );
};

const MessageContent = ({ content }: { content: string | ContentItem[] | null }) => {
  if (!content) return null;

  if (typeof content === 'string') {
    return (
      <p className="text-sm w-fit rounded-lg p-3 bg-brand text-white dark:text-black break-words whitespace-pre-wrap">
        {content}
      </p>
    );
  }

  return (
    <div className="flex flex-col items-end w-full space-y-4">
      {content.map((item, idx) => {
        if (item.type === 'text' && item?.text?.trim() !== '') {
          return (
            <p
              key={idx}
              className="text-sm w-fit rounded-lg p-3 bg-brand text-white dark:text-black break-words whitespace-pre-wrap"
            >
              {item.text}
            </p>
          );
        }

        if (item.type === 'image_url') {
          return (
            <div key={idx} className="rounded-lg p-2 bg-brand text-white dark:text-black">
              <Image
                src={item.image_url.url}
                alt="User uploaded image"
                width={100}
                height={100}
                className="rounded-lg"
              />
            </div>
          );
        }
        return null;
      })}
    </div>
  );
};
