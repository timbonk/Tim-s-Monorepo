'use client';

import { useState, useRef, useEffect, useCallback } from 'react';
import { TableCell } from '@/components/ui/table';
import { Badge } from '@/components/ui/badge';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { useUpdateQATicket, useGetQAAttributes } from '../page.state';
import { useAtomValue } from 'jotai';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { TicketCell } from '@/app/(dashboard)/tickets/components/tickets-table/components/ticket-cell';
import { QAPriority, QAStatus, QATicket, QATicketFilters } from '../types';
import { BodySmall } from '@/components/typography/brand';
import { formatDate } from '@/lib/formatters/formatDate';
import { Textarea } from '@/components/ui/textarea';

interface QATicketCellProps {
  value: any;
  cellKey: string;
  rowIndex: number;
  columnIndex: number;
  style?: React.CSSProperties;
  fullData?: QATicket;
  isSecondary?: boolean;
  copyable?: boolean;
  isExternalLink?: boolean;
  isInternalLink?: boolean;
  isPrimaryColumn?: boolean;
  isAdditionalRow?: boolean;
  additionalRowType?: string;
  isLastAdditionalRow?: boolean;
  combinedFilters?: QATicketFilters;
  iconProps?: {
    icon?: any;
    className?: string;
  };
}

export const QATicketCell = ({
  value,
  cellKey,
  rowIndex,
  columnIndex,
  style,
  fullData,
  isSecondary,
  copyable,
  isExternalLink,
  isInternalLink,
  isPrimaryColumn,
  isAdditionalRow,
  additionalRowType,
  isLastAdditionalRow,
  combinedFilters,
  iconProps,
  ...props
}: QATicketCellProps & { isLastAdditionalRow?: boolean }) => {
  const [isUpdating, setIsUpdating] = useState(false);
  const [isPriorityOpen, setIsPriorityOpen] = useState(false);
  const [isStatusOpen, setIsStatusOpen] = useState(false);
  const updateQATicket = useUpdateQATicket();
  const globalTicketFilter = useAtomValue(globalTicketFilterAtom);
  const { data: qaAttributes } = useGetQAAttributes(globalTicketFilter.ticket_medium);

  const callNotesAreaRef = useRef<HTMLTextAreaElement>(null);
  const reviewerNotesAreaRef = useRef<HTMLTextAreaElement>(null);

  // Debounced state for call_notes and review_comments
  const [callNotesValue, setCallNotesValue] = useState(value || '');
  const [reviewNotesValue, setReviewNotesValue] = useState(value || '');
  const callNotesDebounceRef = useRef<NodeJS.Timeout | null>(null);
  const reviewNotesDebounceRef = useRef<NodeJS.Timeout | null>(null);
  const prevTicketIdRef = useRef<string | undefined>(undefined);
  const isSavingCallNotesRef = useRef<boolean>(false);
  const isSavingReviewNotesRef = useRef<boolean>(false);

  // Update local state when value changes for the same ticket
  useEffect(() => {
    if (cellKey === 'call_notes') {
      setCallNotesValue(value || '');
    }
    if (cellKey === 'review_comments') {
      setReviewNotesValue(value || '');
    }
  }, [value, cellKey]);

  // Debounced save function for call_notes
  const debouncedSaveCallNotes = useCallback(() => {
    if (callNotesDebounceRef.current) clearTimeout(callNotesDebounceRef.current);
    callNotesDebounceRef.current = setTimeout(() => {
      if (fullData?.id && callNotesValue !== value && !isSavingCallNotesRef.current) {
        isSavingCallNotesRef.current = true;
        updateQATicket.mutate(
          { id: fullData.id, call_notes: callNotesValue },
          {
            onSettled: () => {
              isSavingCallNotesRef.current = false;
            },
          },
        );
      }
    }, 800);
  }, [callNotesValue, fullData?.id, value, updateQATicket]);

  // Debounced save function for review_comments
  const debouncedSaveReviewNotes = useCallback(() => {
    if (reviewNotesDebounceRef.current) clearTimeout(reviewNotesDebounceRef.current);
    reviewNotesDebounceRef.current = setTimeout(() => {
      if (fullData?.id && reviewNotesValue !== value && !isSavingReviewNotesRef.current) {
        isSavingReviewNotesRef.current = true;
        updateQATicket.mutate(
          { id: fullData.id, review_comments: reviewNotesValue },
          {
            onSettled: () => {
              isSavingReviewNotesRef.current = false;
            },
          },
        );
      }
    }, 800);
  }, [reviewNotesValue, fullData?.id, value, updateQATicket]);

  // Trigger debounced save when values change
  useEffect(() => {
    if (cellKey === 'call_notes' && callNotesValue !== value) {
      debouncedSaveCallNotes();
    }
  }, [callNotesValue, cellKey, value, debouncedSaveCallNotes]);

  useEffect(() => {
    if (cellKey === 'review_comments' && reviewNotesValue !== value) {
      debouncedSaveReviewNotes();
    }
  }, [reviewNotesValue, cellKey, value, debouncedSaveReviewNotes]);

  // Cleanup timeouts when component unmounts
  useEffect(() => {
    return () => {
      if (callNotesDebounceRef.current) {
        clearTimeout(callNotesDebounceRef.current);
        callNotesDebounceRef.current = null;
      }
      if (reviewNotesDebounceRef.current) {
        clearTimeout(reviewNotesDebounceRef.current);
        reviewNotesDebounceRef.current = null;
      }
    };
  }, []);

  const getCellType = (key: string) => {
    if (['created_at', 'finished_at', 'updated_at'].includes(key)) return 'date';
    return 'text';
  };

  const getPriorityColor = (priority: string) => {
    switch (priority) {
      case QAPriority.P0_BLOCKER:
        return 'bg-red-500/10 text-red-500 border-red-500/20';
      case QAPriority.P1_IMPORTANT:
        return 'bg-orange-500/10 text-orange-500 border-orange-500/20';
      case QAPriority.P2_GOOD_TO_HAVE:
        return 'bg-blue-500/10 text-blue-500 border-blue-500/20';
      case QAPriority.P3_TO_DISCUSS:
        return 'bg-purple-500/10 text-purple-500 border-purple-500/20';
      case QAPriority.PENDING:
        return 'bg-yellow-500/10 text-yellow-500 border-yellow-500/20';
      case QAPriority.PASSED:
        return 'bg-green-500/10 text-green-500 border-green-500/20';
      default:
        return 'bg-gray-500/10 text-gray-500 border-gray-500/20';
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case QAStatus.RESOLVED:
        return 'bg-green-500/10 text-green-500 border-green-500/20';
      case QAStatus.IN_PROGRESS:
        return 'bg-blue-500/10 text-blue-500 border-blue-500/20';
      case QAStatus.ACKNOWLEDGED:
        return 'bg-purple-500/10 text-purple-500 border-purple-500/20';
      case QAStatus.BACKLOG:
        return 'bg-gray-500/10 text-gray-500 border-gray-500/20';
      case QAStatus.ISSUE_INVALID:
        return 'bg-red-500/10 text-red-500 border-red-500/20';
      case QAStatus.CUSTOMER_TEAM:
        return 'bg-orange-500/10 text-orange-500 border-orange-500/20';
      case QAStatus.DUPLICATE:
        return 'bg-yellow-500/10 text-yellow-500 border-yellow-500/20';
      case QAStatus.RE_OPENED:
        return 'bg-pink-500/10 text-pink-500 border-pink-500/20';
      default:
        return 'bg-gray-500/10 text-gray-500 border-gray-500/20';
    }
  };

  const handleUpdate = (newValue: string) => {
    if (!fullData || !fullData.id || updateQATicket.isPending || isUpdating) return;
    setIsUpdating(true);
    updateQATicket.mutate(
      {
        id: fullData.id,
        [cellKey]: newValue,
      },
      {
        onSettled: () => setIsUpdating(false),
      },
    );
  };

  const baseClasses = `${columnIndex === 0 ? 'text-left pl-4' : 'text-center'} text-xs`;

  useEffect(() => {
    if (callNotesAreaRef.current) {
      callNotesAreaRef.current.style.height = 'auto';
      callNotesAreaRef.current.style.height = callNotesAreaRef.current.scrollHeight + 'px';
    }
  }, [callNotesValue]); // Re-run when callNotesValue changes

  useEffect(() => {
    if (reviewerNotesAreaRef.current) {
      reviewerNotesAreaRef.current.style.height = 'auto';
      reviewerNotesAreaRef.current.style.height = reviewerNotesAreaRef.current.scrollHeight + 'px';
    }
  }, [reviewNotesValue]); // Re-run when callNotesValue changes

  // Handle call_notes column
  if (cellKey === 'call_notes') {
    return (
      <TableCell className={baseClasses + ' p-0 pl-4'} style={style}>
        <div
          className="flex flex-col w-full h-full relative"
          onClick={(e) => e.stopPropagation()}
          onMouseDown={(e) => e.stopPropagation()}
        >
          <Textarea
            ref={callNotesAreaRef}
            className="w-full bg-background text-xs text-primary outline-none focus:ring-0 focus:outline-none resize-none border-0 p-2"
            value={callNotesValue}
            onChange={(e) => {
              e.stopPropagation();
              if (e.target.value.length <= 1000) {
                setCallNotesValue(e.target.value);
              }
            }}
            onClick={(e) => e.stopPropagation()}
            onFocus={(e) => e.stopPropagation()}
            onBlur={(e) => e.stopPropagation()}
            onKeyDown={(e) => e.stopPropagation()}
            onKeyUp={(e) => e.stopPropagation()}
            // placeholder="Add your call notes here..."
            style={{ minHeight: 60 }}
          />
        </div>
      </TableCell>
    );
  }

  // Handle review_comments column
  if (cellKey === 'review_comments') {
    return (
      <TableCell className={baseClasses + ' p-0 pl-4'} style={style}>
        <div
          className="flex flex-col w-full h-full relative"
          onClick={(e) => e.stopPropagation()}
          onMouseDown={(e) => e.stopPropagation()}
        >
          <Textarea
            ref={reviewerNotesAreaRef}
            className="w-full bg-background text-xs text-primary outline-none focus:ring-0 focus:outline-none resize-none border-0 p-2"
            value={reviewNotesValue}
            onChange={(e) => {
              e.stopPropagation();
              if (e.target.value.length <= 1000) {
                setReviewNotesValue(e.target.value);
              }
            }}
            onClick={(e) => e.stopPropagation()}
            onFocus={(e) => e.stopPropagation()}
            onBlur={(e) => e.stopPropagation()}
            onKeyDown={(e) => e.stopPropagation()}
            onKeyUp={(e) => e.stopPropagation()}
            // placeholder="Add your reviewer notes here..."
            style={{ minHeight: 60 }}
          />
        </div>
      </TableCell>
    );
  }

  // Handle summary column
  if (cellKey === 'summary') {
    return (
      <TableCell className={baseClasses + ' p-0 pl-4'} style={style}>
        <div className="flex flex-col w-full h-full p-2">
          <BodySmall isSecondary={true} className="text-xs">
            {value || 'No summary available'}
          </BodySmall>
        </div>
      </TableCell>
    );
  }

  // Handle date columns (like created_at)
  const cellType = getCellType(cellKey);
  if (cellType === 'date') {
    const formattedDate = formatDate(value);
    const textColorClass = isSecondary ? 'text-secondary' : 'text-secondary';

    return (
      <TableCell className={baseClasses + ' p-0 pl-4'} style={style}>
        <div className={columnIndex === 0 ? 'flex items-start' : 'flex justify-center'}>
          <div className="truncate w-full">
            <span className={textColorClass}>{formattedDate}</span>
          </div>
        </div>
      </TableCell>
    );
  }

  // Handle QA-specific columns
  if (cellKey === 'priority') {
    return (
      <TableCell className={baseClasses + ' p-0 pl-4'} style={style}>
        <div className="flex items-center w-full h-full">
          <Select
            value={value || ''}
            onValueChange={handleUpdate}
            disabled={updateQATicket.isPending || isUpdating}
            onOpenChange={setIsPriorityOpen}
          >
            <SelectTrigger className="w-full h-8 flex items-center justify-center px-2 text-xs border-0 bg-transparent focus:ring-0 focus:outline-none">
              <SelectValue className="truncate w-full">
                <Badge
                  className={
                    value && !isPriorityOpen
                      ? getPriorityColor(value)
                      : 'bg-gray-500/10 text-gray-500 border-gray-500/20'
                  }
                >
                  {value || 'Select'}
                </Badge>
              </SelectValue>
            </SelectTrigger>
            <SelectContent className="z-50 w-full min-w-0">
              {qaAttributes?.priorities?.map((priority) => (
                <SelectItem key={priority} value={priority}>
                  <span className="text-xs">{priority}</span>
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </TableCell>
    );
  }

  // Handle status dropdown
  if (cellKey === 'status') {
    return (
      <TableCell className={baseClasses + ' p-0 pl-4'} style={style}>
        <div className="flex items-center w-full h-full">
          <Select
            value={value || ''}
            onValueChange={handleUpdate}
            disabled={updateQATicket.isPending || isUpdating}
            onOpenChange={setIsStatusOpen}
          >
            <SelectTrigger className="w-full h-8 flex items-center justify-center px-2 text-xs border-0 bg-transparent focus:ring-0 focus:outline-none">
              <SelectValue className="truncate w-full">
                <Badge
                  className={
                    value && !isStatusOpen
                      ? getStatusColor(value)
                      : 'bg-gray-500/10 text-gray-500 border-gray-500/20'
                  }
                >
                  {value || 'Select'}
                </Badge>
              </SelectValue>
            </SelectTrigger>
            <SelectContent className="z-50 w-full min-w-0">
              {qaAttributes?.statuses?.map((status) => (
                <SelectItem key={status} value={status}>
                  <span className="text-xs">{status}</span>
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </TableCell>
    );
  }

  // Handle reviewer dropdown
  if (cellKey === 'reviewer_name') {
    return (
      <TableCell className={baseClasses + ' p-0 pl-4'} style={style}>
        <div className="flex items-center w-full h-full">
          <Select
            value={fullData?.reviewer_id}
            onValueChange={(reviewerId) => {
              if (!fullData || !fullData.id) return;

              const reviewer = qaAttributes?.reviewers?.find((r) => r.user_id === reviewerId);
              if (reviewer) {
                updateQATicket.mutate({
                  id: fullData.id,
                  reviewer_id: reviewerId,
                  reviewer_name: reviewer.user_name,
                });
              }
            }}
            disabled={updateQATicket.isPending || isUpdating}
          >
            <SelectTrigger className="w-full h-8 flex items-center justify-center px-2 text-xs border-0 bg-transparent">
              <SelectValue className="truncate w-full">{value}</SelectValue>
            </SelectTrigger>
            <SelectContent className="z-50 w-full min-w-0">
              {qaAttributes?.reviewers?.map((reviewer) => (
                <SelectItem key={reviewer.user_id} value={reviewer.user_id}>
                  {reviewer.user_name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </TableCell>
    );
  }

  // Handle actions column - delegate to base TicketCell
  if (cellKey === 'actions') {
    return (
      <TicketCell
        value={value}
        cellKey={cellKey}
        rowIndex={rowIndex}
        columnIndex={columnIndex}
        style={style}
        fullData={fullData}
        isSecondary={isSecondary}
        copyable={copyable}
        isExternalLink={isExternalLink}
        isInternalLink={isInternalLink}
        isPrimaryColumn={isPrimaryColumn}
        iconProps={iconProps}
      />
    );
  }

  // For all other columns, use the base TicketCell
  return (
    <TicketCell
      value={value}
      cellKey={cellKey}
      rowIndex={rowIndex}
      columnIndex={columnIndex}
      style={style}
      fullData={fullData}
      isSecondary={isSecondary}
      copyable={copyable}
      isExternalLink={isExternalLink}
      isInternalLink={isInternalLink}
      isPrimaryColumn={isPrimaryColumn}
      iconProps={iconProps}
    />
  );
};
