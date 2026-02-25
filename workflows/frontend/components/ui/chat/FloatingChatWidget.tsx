'use client';

import React, { useEffect, useCallback, useRef, useState } from 'react';
import { SearchWithChat } from '@/app/(dashboard)/tickets/components/search-with-chat/search-with-chat';
import { useAtom, useAtomValue } from 'jotai';
import {
  globalTicketFilterAtom,
  isAtlasSidebarOpenAtom,
  atlasSidebarWidthAtom,
} from '@/jotai/dashboard';
import { motion } from 'framer-motion';
import Image from 'next/image';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { SIDEBAR_SPRING_CONFIG } from '@/constants/sidebar';
import { useKeyboardShortcut } from '@/lib/keyboard/shortcuts';

interface FloatingChatWidgetProps {
  className?: string;
}

export const FloatingChatWidget = ({ className = '' }: FloatingChatWidgetProps) => {
  const [isOpen, setIsOpen] = useAtom(isAtlasSidebarOpenAtom);
  const globalTicketFilter = useAtomValue(globalTicketFilterAtom);
  const shortcutText = useKeyboardShortcut('k');

  // Calculate notch position offset - Atlas widget always stays at right edge
  // Only accounts for Atlas sidebar width when it's open
  const atlasWidth = useAtomValue(atlasSidebarWidthAtom);
  const notchRight = isOpen ? atlasWidth : 0;

  // Draggable Y-axis state (persisted)
  const STORAGE_KEY_BOTTOM = 'floating-chat-widget-bottom';
  const [bottomOffset, setBottomOffset] = useState<number>(() => {
    if (typeof window !== 'undefined') {
      const raw = localStorage.getItem(STORAGE_KEY_BOTTOM);
      const parsed = raw ? parseInt(raw, 10) : NaN;
      return Number.isFinite(parsed) ? parsed : 24; // ~ bottom-6 default
    }
    return 24;
  });
  const isDraggingRef = useRef(false);
  const didMoveRef = useRef(false);
  const startYRef = useRef(0);
  const startBottomRef = useRef(0);

  // Handle keyboard shortcut (Cmd+K or Ctrl+K)
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key === 'k') {
        event.preventDefault();
        setIsOpen((prev) => !prev);
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [setIsOpen]);

  const handleOpenChat = useCallback(() => {
    if (isDraggingRef.current || didMoveRef.current) return;
    setIsOpen(true);
  }, [setIsOpen]);

  // Persist bottom offset
  useEffect(() => {
    if (typeof window !== 'undefined') {
      localStorage.setItem(STORAGE_KEY_BOTTOM, String(bottomOffset));
    }
  }, [bottomOffset]);

  // Drag handlers (Y-axis only)
  const clampBottom = useCallback((value: number) => {
    const min = 12; // px
    const max = typeof window !== 'undefined' ? Math.max(min, window.innerHeight - 96) : 400;
    return Math.min(Math.max(value, min), max);
  }, []);

  const onPointerMove = useCallback(
    (e: PointerEvent) => {
      if (!isDraggingRef.current) return;
      const dy = startYRef.current - e.clientY; // moving up increases bottom
      const next = clampBottom(startBottomRef.current + dy);
      if (Math.abs(dy) > 3) didMoveRef.current = true;
      setBottomOffset(next);
    },
    [clampBottom],
  );

  const endDrag = useCallback(() => {
    if (!isDraggingRef.current) return;
    isDraggingRef.current = false;
    setTimeout(() => {
      didMoveRef.current = false;
    }, 50);
    window.removeEventListener('pointermove', onPointerMove);
    window.removeEventListener('pointerup', endDrag);
    window.removeEventListener('pointercancel', endDrag);
  }, [onPointerMove]);

  const onPointerDown = useCallback(
    (e: React.PointerEvent<HTMLButtonElement>) => {
      if (e.button !== 0) return; // left click only
      isDraggingRef.current = true;
      didMoveRef.current = false;
      startYRef.current = e.clientY;
      startBottomRef.current = bottomOffset;
      window.addEventListener('pointermove', onPointerMove);
      window.addEventListener('pointerup', endDrag);
      window.addEventListener('pointercancel', endDrag);
    },
    [bottomOffset, onPointerMove, endDrag],
  );

  return (
    <>
      {/* Floating Chat Button with Hover Sliders */}
      {!isOpen && (
        <TooltipProvider delayDuration={0}>
          <Tooltip>
            <TooltipTrigger asChild>
              <motion.button
                onClick={handleOpenChat}
                onPointerDown={onPointerDown}
                className={`fixed z-50 select-none ${className} group`}
                aria-label="Open Atlas"
                initial={{ right: notchRight }}
                animate={{ right: notchRight }}
                transition={SIDEBAR_SPRING_CONFIG}
                style={{ bottom: bottomOffset }}
              >
                <div
                  className="h-24 w-7 rounded-l-full border border-white/15 bg-black/70 backdrop-blur-sm hover:bg-black/85 transition-all duration-300 group-hover:w-8 flex items-center justify-center"
                  style={{
                    boxShadow:
                      '0px 0px 0px 1px rgba(255, 255, 255, 0.15), 0px 2px 3px -2px rgba(0, 0, 0, 0.7), 0px 3px 8px -2px rgba(0, 0, 0, 0.7), 0px 4px 12px -4px rgba(0, 0, 0, 0.7)',
                  }}
                >
                  <Image
                    src="/iconWhite.png"
                    alt="Atlas"
                    width={16}
                    height={16}
                    className="opacity-90"
                  />
                </div>
              </motion.button>
            </TooltipTrigger>
            <TooltipContent side="left" className="px-3 py-1.5">
              <div className="flex items-center gap-2">
                <Image
                  src="/iconWhite.png"
                  alt="Atlas"
                  width={14}
                  height={14}
                  className="opacity-90 brightness-100 dark:brightness-0"
                />
                <span>Atlas ({shortcutText})</span>
              </div>
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>
      )}

      {/* Chat Dialog */}
      <SearchWithChat
        ticketMedium={globalTicketFilter.ticket_medium}
        isOpen={isOpen}
        onOpenChange={setIsOpen}
      />
    </>
  );
};
