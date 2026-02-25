import { OpenAIMessage } from '../../../../../types';
import { AssistantMessage } from './message-types/assistant-message';
import { InfoMessage } from './message-types/info-message';
import { StatusMessage } from './message-types/status-message';
import { UserMessage } from './message-types/user-message';
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Construction, Headset, XIcon, LaptopMinimal } from 'lucide-react';
import React, { useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

interface ChatHistoryProps {
  conversation: OpenAIMessage[];
  sendMessage: (messageContent: string | string[]) => void;
}

const ChatHistory = ({ conversation, sendMessage }: ChatHistoryProps) => {
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (messagesEndRef.current) {
      messagesEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [conversation]);

  return (
    <ScrollArea className="h-full overflow-y-auto">
      <div className="space-y-4 pr-4">
        {conversation.map((msg, index) => (
          <div
            key={index}
            className={msg.role === 'user' ? 'flex justify-end' : 'flex justify-start'}
          >
            <div
              className={`flex items-start space-x-2 max-w-[80%] ${
                msg.role === 'user' ? 'flex-row-reverse space-x-reverse' : ''
              }`}
            >
              <AvatarComponent msg={msg} />
              <ChatBubble msg={msg} />
            </div>
          </div>
        ))}

        {/* Used to scroll to the bottom of the chat history */}
        <div ref={messagesEndRef} />

        {/* Options */}
        {/* <MessageSelection sendMessage={sendMessage} /> */}
      </div>
    </ScrollArea>
  );
};

export default ChatHistory;

const ChatBubble = ({ msg }: { msg: OpenAIMessage }) => {
  const userClass = 'rounded-lg px-3 py-2 shadow-sm text-primary';
  const assistantClass = 'rounded-lg px-3 py-2 shadow-sm text-secondary';
  return (
    <div className={`flex flex-col  w-full ${msg.role === 'user' ? 'items-end' : 'items-start'}`}>
      <div className={`w-full ${msg.role === 'user' ? userClass : assistantClass}`}>
        {msg.role === 'internet' && (
          <StatusMessage message={msg} title="Internet Agent" icon={<LaptopMinimal />} />
        )}
        {msg.role === 'guardrail' && (
          <StatusMessage message={msg} title="Guardrail" icon={<Construction />} />
        )}
        {msg.role === 'end_chat' && (
          <StatusMessage message={msg} title="End Chat" icon={<XIcon />} />
        )}
        {msg.role === 'transfer' && (
          <StatusMessage message={msg} title="Transfer" icon={<Headset />} />
        )}
        {msg.role === 'info' && <InfoMessage content={msg.content as string} />}
        {msg.role === 'user' && <UserMessage message={msg} />}
        {msg.role === 'assistant' && <AssistantMessage message={msg} />}
      </div>
    </div>
  );
};

const AvatarComponent = ({ msg }: { msg: OpenAIMessage }) => {
  if (!['user', 'assistant'].includes(msg.role)) {
    return null;
  }
  const fallbackInitials = msg.role === 'user' ? 'U' : 'A';
  return (
    <Avatar className={`w-8 h-8 border  ${msg.role === 'user' ? 'bg-blue-500' : 'bg-green-500'}`}>
      <AvatarFallback>{fallbackInitials}</AvatarFallback>
      {msg.role !== 'user' && <AvatarImage src="/testLogo.png" alt="Bot" />}
    </Avatar>
  );
};

export const MarkdownRenderer = ({
  content,
  compact = false,
}: {
  content: string;
  compact?: boolean;
}) => {
  return (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      components={{
        // Add heading styles
        h1: ({ node, ...props }) => <h1 className="text-3xl font-bold mb-4 p-2" {...props} />,
        h2: ({ node, ...props }) => <h2 className="text-2xl font-bold mb-3 p-2" {...props} />,
        h3: ({ node, ...props }) => <h3 className="text-xl font-bold mb-2 p-2" {...props} />,

        // Ordered & unordered lists
        ol: ({ node, ...props }) => (
          <ol className={`text-sm list-decimal ${compact ? 'ml-0' : 'ml-6'} my-0`} {...props} />
        ),
        ul: ({ node, ...props }) => (
          <ul className={`text-sm list-disc ${compact ? 'ml-0' : 'ml-6'} my-0`} {...props} />
        ),

        // Ensure individual list items inherit the same typography
        li: ({ node, ...props }) => (
          <li
            className="text-sm leading-normal m-0 mb-1 list-inside whitespace-normal [&>p]:inline [&>p]:m-0"
            {...props}
          />
        ),

        // Links
        a: ({ node, ...props }) => (
          <a
            {...props}
            target="_blank"
            rel="noopener noreferrer"
            className="text-blue-500 hover:text-blue-600 underline-offset-4 hover:underline transition-colors"
          />
        ),

        // Paragraphs
        p: ({ node, ...props }) => (
          <p
            className={`text-sm leading-relaxed m-0 whitespace-pre-wrap break-words [overflow-wrap:anywhere] ${compact ? 'p-0' : 'p-2'}`}
            {...props}
          />
        ),

        // Blockquotes
        blockquote: ({ node, ...props }) => (
          <blockquote className="border-l-4 border-border pl-4 my-4 italic" {...props} />
        ),

        // Add pre block styling (wraps code blocks)
        pre: ({ node, ...props }) => (
          <pre className="my-4 rounded overflow-x-auto bg-background p-2" {...props} />
        ),
      }}
    >
      {content}
    </ReactMarkdown>
  );
};
