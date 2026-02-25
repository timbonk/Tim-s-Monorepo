import { MarkdownRenderer } from '@/app/(dashboard)/agents/detail/components/side-windows/chat-window/components/chat-history';
import { OpenAIMessage } from '@/app/(dashboard)/agents/types';
import { Body, BodySmall } from '@/components/typography/brand';
import { motion, AnimatePresence } from 'framer-motion';
import { useState } from 'react';

interface EmailListProps {
  messages: OpenAIMessage[];
}

const emailVariants = {
  initial: {
    opacity: 0,
    y: 20,
  },
  animate: {
    opacity: 1,
    y: 0,
    transition: {
      duration: 0.3,
      ease: 'easeOut',
    },
  },
  exit: {
    opacity: 0,
    transition: {
      duration: 0.2,
    },
  },
};

const contentVariants = {
  collapsed: {
    height: 0,
    opacity: 0,
  },
  expanded: {
    height: 'auto',
    opacity: 1,
    transition: {
      height: {
        duration: 0.3,
      },
      opacity: {
        duration: 0.3,
      },
    },
  },
};

const EmailMessage = ({
  message,
  isOpen,
  onToggle,
}: {
  message: OpenAIMessage;
  isOpen: boolean;
  onToggle: () => void;
}) => {
  const isUser = message.role === 'user';

  return (
    <div
      className={`!max-w-[560px] rounded-lg border shadow-sm ${
        isUser ? 'border-brand-600/30 bg-brand-950/10' : 'border-zinc-700/30 bg-zinc-50/5'
      }`}
    >
      <button
        onClick={onToggle}
        className={`w-full py-2 px-4 text-left flex items-center justify-between ${
          isUser ? 'bg-brand-600/20 hover:bg-brand-600/30' : 'bg-zinc-800/20 hover:bg-zinc-800/30'
        } rounded-t-lg transition-colors duration-200`}
      >
        <Body>{isUser ? 'User' : 'Assistant'}</Body>
        <svg
          className={`w-5 h-5 transform transition-transform flex-shrink-0 ${
            isOpen ? 'rotate-180' : ''
          } ${isUser ? 'text-brand-200' : 'text-zinc-300'}`}
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
        </svg>
      </button>
      <AnimatePresence>
        {isOpen && (
          <motion.div
            variants={contentVariants}
            initial="collapsed"
            animate="expanded"
            exit="collapsed"
            className="overflow-hidden"
          >
            <div
              className={`p-4 border-t ${isUser ? 'border-brand-600/20' : 'border-zinc-700/20'}`}
            >
              <div className="break-words overflow-wrap-anywhere">
                {typeof message.content === 'string' ? (
                  isUser ? (
                    <BodySmall>{message.content}</BodySmall>
                  ) : (
                    <div className="prose prose-invert max-w-none prose-p:text-zinc-100">
                      <MarkdownRenderer content={message.content} />
                    </div>
                  )
                ) : (
                  <p>Unsupported message format</p>
                )}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};

export const EmailMessageList = ({ messages }: EmailListProps) => {
  const [openMessageIndexes, setOpenMessageIndexes] = useState<Set<number>>(new Set());

  // I think this is a bad experience
  // Set the last message as open by default
  // useEffect(() => {
  //   if (messages.length > 0) {
  //     setOpenMessageIndexes(new Set([messages.length - 1]));
  //   }
  // }, [messages.length]); // Only run when messages length changes

  const handleToggle = (index: number) => {
    setOpenMessageIndexes((prev) => {
      const newSet = new Set(prev);
      if (newSet.has(index)) {
        newSet.delete(index);
      } else {
        newSet.add(index);
      }
      return newSet;
    });
  };

  return (
    <div className="h-full w-full overflow-y-auto space-y-2">
      <AnimatePresence initial={false}>
        {messages.map((message, index) => {
          if (!message.content) return null;

          return (
            <motion.div
              key={index}
              variants={emailVariants}
              initial="initial"
              animate="animate"
              exit="exit"
            >
              <EmailMessage
                message={message}
                isOpen={openMessageIndexes.has(index)}
                onToggle={() => handleToggle(index)}
              />
            </motion.div>
          );
        })}
      </AnimatePresence>
    </div>
  );
};
