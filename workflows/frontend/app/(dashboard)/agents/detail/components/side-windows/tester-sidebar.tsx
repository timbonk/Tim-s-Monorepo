'use client';

import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { cn } from '@/lib/utils';
import { useAtom, useAtomValue } from 'jotai';
import {
  atlasSidebarWidthAtom,
  isAtlasSidebarOpenAtom,
  SidebarContentMode,
  testerSidebarWidthAtom,
} from '@/jotai/dashboard';
import { useTesterSidebar } from '@/app/(dashboard)/agents/hooks/useTesterSidebar';
import { motion } from 'framer-motion';
import { selectedAgentAtom, selectedChannelAtom } from '@/jotai/agents';
import { AgentType, Channel } from '../../../types';
import ChatWindow from './chat-window/chat-window';
import VoiceChat from './voice-chat/voice-chat';
import HistoryWindow from './history-window/history-window';
import {
  SIDEBAR_SPRING_CONFIG,
  TESTER_SIDEBAR_MAX_WIDTH,
  TESTER_SIDEBAR_MIN_WIDTH,
} from '@/constants/sidebar';

export const TesterSidebar = () => {
  const [isResizing, setIsResizing] = useState(false);
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const channel = useAtomValue(selectedChannelAtom);
  const atlasSidebarWidth = useAtomValue(atlasSidebarWidthAtom);
  const isAtlasSidebarOpen = useAtomValue(isAtlasSidebarOpenAtom);
  const [sidebarWidth, setSidebarWidth] = useAtom(testerSidebarWidthAtom);

  const { mode: sidebarContentMode, open: isOpen, setOpen } = useTesterSidebar();

  // Simple handler for history window toggle - just closes the sidebar
  const handleHistoryToggle = useCallback(() => {
    setOpen(false);
  }, [setOpen]);

  // Memoize sidebar content based on mode
  const sidebarContent = useMemo(() => {
    // Show history window when in history mode
    if (sidebarContentMode === SidebarContentMode.HISTORY) {
      return <HistoryWindow isHistoryVisible={true} onHistoryToggle={handleHistoryToggle} />;
    }

    // Show tester content when in tester mode
    if (sidebarContentMode === SidebarContentMode.TESTER) {
      // Voice agent or multimodal in voice channel
      if (
        selectedAgent?.agent_type === AgentType.VOICE ||
        (selectedAgent?.agent_type === AgentType.MULTI_MODAL && channel === Channel.VOICE)
      ) {
        return <VoiceChat />;
      }
      // Chat agent or multimodal in chat channel
      if (
        selectedAgent?.agent_type === AgentType.CHAT ||
        (selectedAgent?.agent_type === AgentType.MULTI_MODAL && channel === Channel.CHAT)
      ) {
        return <ChatWindow />;
      }
      // No agent or unsupported type
      return (
        <div className="flex items-center justify-center h-full text-secondary/70">
          <p>No agent selected or agent type not supported</p>
        </div>
      );
    }

    // Default: empty state
    return null;
  }, [sidebarContentMode, selectedAgent?.agent_type, channel, handleHistoryToggle]);

  // Tester slides under Atlas - position to the left of Atlas when it's open, otherwise at right edge
  // This keeps tester visible even when Atlas is open
  const targetRight = isAtlasSidebarOpen ? atlasSidebarWidth : 0;

  const handleResizeStart = useCallback((event: React.MouseEvent) => {
    event.preventDefault();
    event.stopPropagation();
    setIsResizing(true);
  }, []);

  useEffect(() => {
    if (!isResizing) return;

    const handleMouseMove = (event: MouseEvent) => {
      event.preventDefault();
      // Measure from the current right edge (which shifts when Atlas is open)
      const rightEdge = window.innerWidth - targetRight;
      const newWidth = rightEdge - event.clientX;
      const clampedWidth = Math.max(
        TESTER_SIDEBAR_MIN_WIDTH,
        Math.min(newWidth, TESTER_SIDEBAR_MAX_WIDTH, rightEdge * 0.9),
      );
      setSidebarWidth(clampedWidth);
    };

    const handleMouseUp = (event: MouseEvent) => {
      event.preventDefault();
      setIsResizing(false);
    };

    document.addEventListener('mousemove', handleMouseMove);
    document.addEventListener('mouseup', handleMouseUp);
    document.body.style.userSelect = 'none';
    document.body.style.cursor = 'ew-resize';

    return () => {
      document.removeEventListener('mousemove', handleMouseMove);
      document.removeEventListener('mouseup', handleMouseUp);
      document.body.style.userSelect = '';
      document.body.style.cursor = '';
    };
  }, [isResizing, setSidebarWidth, targetRight]);

  return (
    <motion.div
      key="tester-sidebar"
      className="fixed top-0 bottom-0 z-40 overflow-hidden bg-background border-l border-border"
      style={{
        boxShadow: 'none',
        pointerEvents: isOpen ? 'auto' : 'none',
        width: sidebarWidth,
        transition: isResizing ? 'none' : 'width 0.3s ease-out',
      }}
      initial={false}
      animate={{
        right: isOpen ? targetRight : -sidebarWidth,
        opacity: isOpen ? 1 : 0,
      }}
      transition={SIDEBAR_SPRING_CONFIG}
      aria-hidden={!isOpen}
    >
      {/* Resize Handle */}
      <div
        className={cn(
          'absolute left-0 top-0 bottom-0 w-3 cursor-ew-resize hover:bg-primary/10 transition-all duration-200 group z-50',
          isResizing && 'bg-primary/10',
        )}
        onMouseDown={handleResizeStart}
        style={{ marginLeft: '-2px' }}
      >
        <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 w-1 h-16 bg-transparent group-hover:bg-primary/40 rounded-full transition-all duration-200" />
      </div>

      {/* Title removed to avoid stacked headers with Chat/Voice preview */}

      {/* Sidebar Content */}
      <div className="h-full overflow-hidden">{sidebarContent}</div>
    </motion.div>
  );
};
