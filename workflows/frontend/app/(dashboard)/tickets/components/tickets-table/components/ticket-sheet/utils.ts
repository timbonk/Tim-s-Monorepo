import {
  ChatTicket,
  VoiceTicket,
  EmailTicket,
  EmailMessage,
} from '@/app/(dashboard)/tickets/types';
import {
  TestCase,
  OpenAIMessage,
  MessageRole,
  ContentItem,
  TextInput,
} from '@/app/(dashboard)/agents/types';
import { formatDate } from '@/lib/formatters/formatDate';

/**
 * Shared utilities for test case creation from tickets
 */
/**
 * Converts a ticket into test case format for the TestCaseDialog
 */
export const convertTicketToTestCase = (
  ticket: ChatTicket | VoiceTicket | EmailTicket,
): Partial<TestCase> => {
  const baseTestCase: Partial<TestCase> = {
    name: `Test case from ${getTicketIdentifier(ticket)}`,
    description: `Generated from ticket on ${formatDate(ticket.created_at, true)}`,
    max_steps: 20,
    simulations_per_run: 3,
    when_to_fail: ['Never'],
    tags: [],
    // Initialize empty - assignments are added when the test case is saved via TestCaseDialog
    assignments: [],
  };

  // Voice (most specific)
  if ('call_id' in ticket) {
    baseTestCase.sample_conversation =
      ticket.messages && ticket.messages.length > 0
        ? ticket.messages
        : convertTranscriptToMessages(ticket.transcript);
    baseTestCase.user_scenario_guide = ticket.session_analysis?.summary || '';
    baseTestCase.tags = ticket.call_tags || [];
  }
  // Email (check for 'subject' which is unique to email tickets)
  else if ('subject' in ticket) {
    baseTestCase.sample_conversation = convertEmailsToMessages(ticket.messages);
    baseTestCase.user_scenario_guide = ticket.session_analysis?.summary || '';
    baseTestCase.tags = ticket.tags || [];
  }
  // Chat (fallback)
  else {
    const chat = ticket as ChatTicket;
    baseTestCase.sample_conversation = chat.messages;
    baseTestCase.user_scenario_guide = chat.session_analysis?.summary || '';
    baseTestCase.tags = chat.chat_tags || [];
  }

  return baseTestCase;
};

const getTicketIdentifier = (ticket: ChatTicket | VoiceTicket | EmailTicket): string => {
  if ('conversation_id' in ticket) return ticket.conversation_id;
  if ('call_id' in ticket) return ticket.call_id;
  return 'unknown';
};

type TranscriptEntry = { speaker?: string; text?: string; content?: string };

const convertTranscriptToMessages = (transcript?: TranscriptEntry[]): OpenAIMessage[] => {
  if (Array.isArray(transcript)) {
    return transcript.map((entry) => ({
      role: entry.speaker === 'agent' ? MessageRole.ASSISTANT : MessageRole.USER,
      content: entry.text || entry.content || '',
    }));
  }
  return [];
};

const isTextItem = (item: ContentItem): item is TextInput => {
  return item.type === 'text' && (item as TextInput).text !== undefined;
};

const convertEmailsToMessages = (emails: EmailMessage[]): OpenAIMessage[] => {
  return emails.map((email) => {
    let content = '';
    if (typeof email.content === 'string') {
      content = email.content;
    } else if (Array.isArray(email.content)) {
      const textItems = email.content.filter(isTextItem) as TextInput[];
      content = textItems.map((ti) => ti.text).join('\n');
    }
    return {
      role: email.role as OpenAIMessage['role'],
      content,
    };
  });
};

import React, { RefObject, useEffect, useState, useRef } from 'react';

interface UseScrollAreaHeightProps {
  contentRef: RefObject<HTMLDivElement>;
  tabsHeaderRef: RefObject<HTMLDivElement>;
  containerRef: RefObject<HTMLDivElement>;
  isExpanded?: boolean;
  isSummaryExpanded?: boolean;
}

export const useScrollAreaHeight = ({
  contentRef,
  tabsHeaderRef,
  containerRef,
  isExpanded,
  isSummaryExpanded,
}: UseScrollAreaHeightProps) => {
  const [scrollAreaHeight, setScrollAreaHeight] = useState('60vh');
  const lastCalcTime = useRef(0);

  const resizeCalc = React.useCallback(() => {
    if (contentRef.current && tabsHeaderRef.current && containerRef.current) {
      const viewportHeight = window.innerHeight;
      const contentHeight = contentRef.current.offsetHeight;
      const tabsHeaderHeight = tabsHeaderRef.current.offsetHeight;
      const containerRect = containerRef.current.getBoundingClientRect();
      const containerTopOffset = containerRect.top;
      const additionalPadding = 32;
      const availableHeight =
        viewportHeight -
        containerTopOffset -
        contentHeight -
        tabsHeaderHeight -
        (isSummaryExpanded ? 0 : 32) -
        additionalPadding;
      setScrollAreaHeight(`${availableHeight}px`);
    }
  }, [contentRef, tabsHeaderRef, containerRef, isSummaryExpanded]);

  // Throttled version for the resize listener
  const throttledResizeHandler = React.useCallback(() => {
    const now = Date.now();
    if (now - lastCalcTime.current < 500) return;
    lastCalcTime.current = now;
    resizeCalc();
  }, [resizeCalc]);

  // Public, always-eager recalculation
  const calculateScrollAreaHeight = React.useCallback(resizeCalc, [resizeCalc]);

  useEffect(() => {
    calculateScrollAreaHeight();
    window.addEventListener('resize', throttledResizeHandler);

    if (isExpanded !== undefined) {
      const timer = setTimeout(calculateScrollAreaHeight, 0);
      return () => clearTimeout(timer);
    }

    return () => {
      window.removeEventListener('resize', throttledResizeHandler);
    };
  }, [isExpanded, calculateScrollAreaHeight, throttledResizeHandler]);

  return { value: scrollAreaHeight, recalculate: calculateScrollAreaHeight };
};
