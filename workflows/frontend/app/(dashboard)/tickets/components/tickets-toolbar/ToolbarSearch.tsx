'use client';

import React, { useRef, useEffect } from 'react';
import MagnifierIcon from '@/app/components/icons/nucleo/outline/magnifier';
import { cn } from '@/lib/utils';
import { TOOLBAR_ELEVATION_SHADOW } from './constants';

export interface ToolbarSearchProps {
  placeholder?: string;
  value?: string;
  onChange?: (value: string) => void;
  shortcutKey?: string;
  className?: string;
}

export const ToolbarSearch: React.FC<ToolbarSearchProps> = ({
  placeholder = 'Search tickets',
  value = '',
  onChange,
  shortcutKey = '/',
  className,
}) => {
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      const normalizedShortcutKey = shortcutKey.toLowerCase();
      if (
        normalizedShortcutKey &&
        e.key.toLowerCase() === normalizedShortcutKey &&
        !e.metaKey &&
        !e.ctrlKey &&
        !(e.target instanceof HTMLInputElement) &&
        !(e.target instanceof HTMLTextAreaElement) &&
        !(e.target as HTMLElement)?.isContentEditable
      ) {
        e.preventDefault();
        inputRef.current?.focus();
      }
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [shortcutKey]);

  return (
    <div
      className={cn(
        'flex flex-1 items-center gap-1.5 h-7 min-w-0 bg-[#fcfcfc] p-1.5 rounded-lg overflow-hidden',
        className,
      )}
      style={{ boxShadow: TOOLBAR_ELEVATION_SHADOW }}
    >
      <div className="flex items-center justify-center size-5 rounded-md shrink-0">
        <MagnifierIcon width={12} height={12} stroke="#202020" />
      </div>
      <div className="flex flex-1 items-center gap-2.5 h-4 min-w-0">
        <input
          ref={inputRef}
          type="text"
          value={value}
          onChange={(e) => onChange?.(e.target.value)}
          placeholder={placeholder}
          className="flex-1 min-w-0 bg-transparent text-[13px] leading-4 text-[#202020] placeholder:text-[#8d8d8d] outline-none"
        />
      </div>
      {shortcutKey && (
        <div className="flex items-center justify-center h-4 min-w-[16px] px-1 bg-black/[0.06] border border-black/[0.06] rounded shrink-0">
          <span className="text-[10px] leading-4 text-[#646464] font-mono text-center">
            {shortcutKey}
          </span>
        </div>
      )}
    </div>
  );
};
