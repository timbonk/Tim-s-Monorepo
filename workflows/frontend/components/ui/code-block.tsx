import { cn } from '@/lib/utils';
import React from 'react';

interface CodeBlockProps {
  content: string;
  language?: string;
  className?: string;
}

export const CodeBlock = ({ content, language = 'text', className }: CodeBlockProps) => {
  return (
    <pre
      className={cn(
        'rounded p-4 overflow-x-hidden overflow-y-auto bg-background-color/60 dark:bg-zinc-900/50 text-primary dark:text-zinc-100 text-sm font-mono max-w-full break-all',
        className,
      )}
    >
      <code className={`language-${language} whitespace-pre-wrap break-all`}>{content}</code>
    </pre>
  );
};
