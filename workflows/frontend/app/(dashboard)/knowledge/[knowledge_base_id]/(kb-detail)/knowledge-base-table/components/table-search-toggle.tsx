'use client';

import { cn } from '@/lib/utils';
import { FileText, Link2 } from 'lucide-react';
import * as React from 'react';

interface DocSourceToggleProps {
  value: 'doc' | 'source';
  onChange: (value: 'doc' | 'source') => void;
  className?: string;
}

export const DocSourceToggle = ({ value, onChange, className }: DocSourceToggleProps) => {
  return (
    <div
      className={cn(
        'inline-flex h-12 items-center justify-center rounded-lg bg-muted p-1',
        className,
      )}
    >
      <button
        onClick={() => onChange('doc')}
        className={cn(
          'inline-flex items-center justify-center rounded-md px-3 py-2.5 text-sm font-medium transition-all',
          'hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2',
          'disabled:pointer-events-none disabled:opacity-50',
          value === 'doc' && 'bg-background/65 text-foreground shadow-sm',
        )}
      >
        <FileText className="mr-2 h-4 w-4" />
        Doc
      </button>
      <button
        onClick={() => onChange('source')}
        className={cn(
          'inline-flex items-center justify-center rounded-md px-3 py-2.5 text-sm font-medium transition-all',
          'hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2',
          'disabled:pointer-events-none disabled:opacity-50',
          value === 'source' && 'bg-background/65 text-foreground shadow-sm',
        )}
      >
        <Link2 className="mr-2 h-4 w-4" />
        Source
      </button>
    </div>
  );
};
