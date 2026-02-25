import { StatusCell } from '@/app/(dashboard)/knowledge/shared/table-cells/status-cell';
import { formatDuration, formatList } from '@/app/(dashboard)/utils';
import { FilterValueBadge } from '@/app/(dashboard)/tickets/components/tickets-toolbar/filter-shared/FilterValueBadge';
import DotsIcon from '@/app/components/icons/nucleo/outline/dots';
import { TableCell } from '@/components/ui/table';
import { formatPhoneNumber } from '@/lib/formatters/formatPhoneNumber';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { Button } from '@/components/ui/button';
import {
  Edit,
  Trash2,
  Copy,
  ExternalLink,
  LucideIcon,
  Play,
  Pause,
  View,
  Ticket,
  MessageCircle,
} from 'lucide-react';
import { AgentDetailFiles, AgentDetailFolders, AgentType } from '@/app/(dashboard)/agents/types';
const formatTicketDate = (value: any): string => {
  if (value === 0 || !value) return '-';
  const date = new Date(value);
  const now = new Date();
  const month = date.toLocaleString('en-US', { month: 'short' });
  const day = date.getDate();
  const hours = date.getHours();
  const minutes = date.getMinutes().toString().padStart(2, '0');
  const ampm = hours >= 12 ? 'pm' : 'am';
  const h = hours % 12 || 12;
  if (date.getFullYear() !== now.getFullYear()) {
    return `${month} ${day}, ${date.getFullYear()}, ${h}:${minutes}${ampm}`;
  }
  return `${month} ${day}, ${h}:${minutes}${ampm}`;
};
import { WithIcon } from '@/components/typography/brand';
import { toast } from 'sonner';
import { cn } from '@/lib/utils';
import React from 'react';
import { APP_ROUTES } from '@/app/routes';
import { useRouter } from 'next/navigation';
import { useSetSidebarBackState } from '@/jotai/navigation';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { WHATSAPP_SENDER_STATUS } from '@/app/(dashboard)/mobile_numbers/types';

interface TicketCellProps {
  value: any;
  cellKey: string;
  rowIndex: number;
  isFirstCell?: boolean;
  columnIndex: number;
  width?: string;
  style?: React.CSSProperties;
  copyable?: boolean;
  isExternalLink?: boolean;
  isInternalLink?: boolean;
  isPrimaryColumn?: boolean;
  iconProps?: {
    icon?: LucideIcon;
    className?: string;
  };
  fullData?: any;
  onPlayPause?: (id: string, audioUrl: string) => void;
  playingId?: string | null;
  isSecondary?: boolean;
  noWrapper?: boolean;
}

const PassthroughCell = ({ children }: { children?: React.ReactNode; [key: string]: any }) => (
  <>{children}</>
);

export const TicketCell = ({
  value,
  cellKey,
  rowIndex,
  columnIndex,
  style,
  copyable,
  isExternalLink,
  isInternalLink,
  isPrimaryColumn,
  iconProps,
  fullData,
  onPlayPause,
  playingId,
  isSecondary,
  noWrapper = false,
}: TicketCellProps) => {
  const router = useRouter();
  const Cell = noWrapper ? PassthroughCell : TableCell;
  const textColorClass = isSecondary
    ? 'text-secondary'
    : isPrimaryColumn
      ? 'text-primary'
      : 'text-secondary';

  const copyToClipboard = (text: string, type?: string) => {
    let cleanText = text;
    if (type === 'phoneNumber') {
      cleanText = cleanText?.replace(/[-()\s ]/g, '');
    }

    navigator.clipboard.writeText(cleanText).then(
      () => {
        toast.success('Copied to clipboard');
      },
      (err) => {
        console.error('Could not copy text: ', err);
        toast.error('Failed to copy');
      },
    );
  };

  const getCellType = (key: string) => {
    if (key === 'agent_name') return 'agentBadge';
    if (
      [
        'agent_id',
        'agent_version',
        'conversation_id',
        'messages',
        'notes',
        'ticket_type',
        'sentiment_score',
        'call_id',
        'subject',
        'title',
        'source',
      ].includes(key)
    )
      return 'text';

    if (['to_number', 'from_number', 'phone_number'].includes(key)) return 'phoneNumber';
    if (['created_at', 'finished_at', 'updated_at'].includes(key)) return 'date';
    if (['reason', 'status'].includes(key)) return 'status';
    if (key === 'session_analysis.resolution_status') return 'resolutionStatus';
    if (['duration_seconds'].includes(key)) return 'duration';
    if (['tags'].includes(key)) return 'list';
    if (key === 'session_analysis.sentiment') return 'sentiment';
    if (key === 'group') return 'group';
    if (key === 'actions') return 'actions';
    if (key === 'type') return 'agentType';
    if (key === 'think') return 'icon';
    if (key === 'audio_button') return 'audio_button';
    if (key === 'description') return 'description';
    return 'text';
  };

  const cellType = getCellType(cellKey);

  const baseClasses = 'text-left pl-4 text-xs';
  const contentClasses = 'truncate';

  // Determine the correct agent_id to use for routing
  let agentIdForRoute = null;

  // If this is agent_name, try to find the corresponding agent_id from the row data
  if (isInternalLink && cellKey === 'agent_name' && fullData && fullData.agent_id) {
    agentIdForRoute = fullData.agent_id;
  }

  const internalRoute =
    ['agent_name', 'agent_id'].includes(cellKey) && agentIdForRoute
      ? APP_ROUTES.AGENTS.DETAIL.TAB(
          AgentDetailFolders.POLICIES + '_' + AgentDetailFiles.RULES,
          agentIdForRoute,
        )
      : null;

  const DefaultCase = (
    <Cell className={baseClasses} style={style}>
      <div className={`${contentClasses} flex items-center`}>-</div>
    </Cell>
  );

  // Common wrapper component for copyable cells
  const CopyableCell = ({
    children,
    textValue,
    type,
  }: {
    children: React.ReactNode;
    textValue: string;
    type?: string;
  }) => {
    // Don't show copy option for empty or placeholder values
    const isValueEmpty = !textValue || textValue === '-' || textValue === '—';

    if (!copyable || isValueEmpty) {
      return <div className={`truncate w-full min-w-0 text-left`}>{children}</div>;
    }

    return (
      <div className={`relative group/copy hover:bg-muted/30 rounded w-full min-w-0 text-left`}>
        <span
          className={`inline-flex items-center justify-start w-full min-w-0`}
          style={{ maxWidth: 'calc(100% - 8px)' }}
        >
          <span className="truncate min-w-0 flex-1">{children}</span>
          <button
            onClick={(e) => {
              e.stopPropagation();
              copyToClipboard(textValue, type);
            }}
            className="ml-2 opacity-0 group-hover/copy:opacity-100 transition-opacity flex-shrink-0"
            title="Copy to clipboard"
          >
            <Copy className="h-3.5 w-3.5 text-secondary hover:text-primary" />
          </button>
        </span>
      </div>
    );
  };

  // External link cell with a clickable icon
  const ExternalLinkCell = ({
    children,
    linkUrl,
  }: {
    children: React.ReactNode;
    linkUrl: string;
  }) => {
    // Don't show link for empty values
    const isValueEmpty = !linkUrl || linkUrl === '-' || linkUrl === '—';

    if (!isExternalLink || isValueEmpty) {
      return <div className={`truncate w-full min-w-0 text-left`}>{children}</div>;
    }

    // Function to handle external link click
    const handleOpenLink = (e: React.MouseEvent) => {
      e.stopPropagation();
      window.open(linkUrl, '_blank', 'noopener,noreferrer');
    };

    return (
      <div className={`relative group/link hover:bg-muted/30 rounded w-full min-w-0 text-left`}>
        <span className={`inline-flex items-center justify-start w-full min-w-0`}>
          <span className="truncate min-w-0 flex-1">{children}</span>
          <button
            onClick={handleOpenLink}
            className="ml-2 opacity-0 group-hover/link:opacity-100 transition-opacity flex-shrink-0"
            title="Open link"
          >
            <ExternalLink className="h-3.5 w-3.5 text-blue-500 hover:text-blue-400" />
          </button>
        </span>
      </div>
    );
  };

  // Internal link cell with an underline on hover
  const InternalLinkCell = ({
    children,
    internalRoute,
    textValue,
  }: {
    children: React.ReactNode;
    internalRoute: string;
    textValue?: string;
  }) => {
    const setSidebarBackState = useSetSidebarBackState();
    // Don't show link for empty values
    const isValueEmpty = !internalRoute || internalRoute === '-' || internalRoute === '—';

    if (isValueEmpty) {
      return <div className={`truncate w-full min-w-0 text-left`}>{children}</div>;
    }

    // Function to handle internal link click
    const handleOpenLink = (e: React.MouseEvent) => {
      e.stopPropagation();
      setSidebarBackState();
      router.push(internalRoute);
    };

    // If the cell is also copyable, add a copy button
    if (copyable && textValue) {
      return (
        <div className={`relative group/link hover:bg-muted/30 rounded w-full min-w-0 text-left`}>
          <span className={`inline-flex items-center justify-start w-full min-w-0`}>
            <span
              className="truncate min-w-0 flex-1 hover:underline cursor-pointer max-w-full"
              onClick={handleOpenLink}
            >
              {children}
            </span>
            <button
              onClick={(e) => {
                e.stopPropagation();
                copyToClipboard(textValue);
              }}
              className="ml-2 opacity-0 group-hover/link:opacity-100 transition-opacity flex-shrink-0"
              title="Copy to clipboard"
            >
              <Copy className="h-3.5 w-3.5 text-secondary hover:text-primary" />
            </button>
          </span>
        </div>
      );
    }

    return (
      <div className={`relative group/link hover:bg-muted/30 rounded w-full min-w-0 text-left`}>
        <span className={`inline-flex items-center justify-start w-full min-w-0`}>
          <span
            className="truncate min-w-0 flex-1 hover:underline cursor-pointer"
            onClick={handleOpenLink}
          >
            {children}
          </span>
        </span>
      </div>
    );
  };

  // If the value is a valid React element (e.g., a Skeleton placeholder), render it directly
  if (React.isValidElement(value)) {
    return (
      <Cell className="text-left pl-4 text-xs" style={style}>
        {value}
      </Cell>
    );
  }

  switch (cellType) {
    case 'audio_button':
      if (!onPlayPause) return DefaultCase;

      const voiceId = value;

      return (
        <Cell className={baseClasses} style={style}>
          <div className="flex">
            <Button
              variant="ghost"
              size="icon"
              className="h-8 w-8"
              onClick={(e) => {
                e.stopPropagation();
                onPlayPause(voiceId, 'placeholder_for_audio_url');
              }}
            >
              {playingId === voiceId ? <Pause size={16} /> : <Play size={16} />}
            </Button>
          </div>
        </Cell>
      );

    case 'icon':
      const IconComponent = iconProps?.icon || ExternalLink;

      return (
        <Cell className={baseClasses} style={style}>
          <div className="flex">
            <div>
              <IconComponent
                className={cn(
                  'h-4 w-4 text-secondary opacity-0 group-hover:opacity-100 transition-opacity hover:text-primary',
                  iconProps?.className,
                )}
              />
            </div>
          </div>
        </Cell>
      );

    case 'group':
      const groupValue = value === 'Unknown' ? '-' : value ? value : '-';
      return (
        <Cell className={baseClasses} style={style}>
          <CopyableCell textValue={groupValue}>{groupValue}</CopyableCell>
        </Cell>
      );

    case 'phoneNumber':
      const phoneNumberValue = typeof value === 'object' ? value?.value : value;
      const phoneValue = phoneNumberValue ? formatPhoneNumber(phoneNumberValue) : '-';

      if (cellKey === 'from_number') {
        return phoneValue !== '-' ? (
          <Cell className={baseClasses} style={style}>
            <div className="flex">
              <CopyableCell textValue={phoneNumberValue || '-'} type="phoneNumber">
                <FilterValueBadge value={phoneValue} filterKey="from_number" />
              </CopyableCell>
            </div>
          </Cell>
        ) : (
          DefaultCase
        );
      }

      const whatsAppSenderSid = typeof value === 'object' ? value?.whatsapp_sender_sid : undefined;
      const whatsAppStatus = typeof value === 'object' ? value?.whatsapp_sender_status : undefined;

      // Determine icon color and tooltip based on status
      const getWhatsAppStatusInfo = () => {
        if (!whatsAppSenderSid) return null;
        if (whatsAppStatus === WHATSAPP_SENDER_STATUS.ONLINE) {
          return {
            color: 'text-green-600 dark:text-green-500',
            tooltip: 'WhatsApp online',
          };
        } else if (whatsAppStatus === WHATSAPP_SENDER_STATUS.OFFLINE) {
          return {
            color: 'text-red-500 dark:text-red-400',
            tooltip: 'WhatsApp offline',
          };
        } else {
          // there is always a status when sid is present
          return {
            color: 'text-yellow-500 dark:text-yellow-400',
            tooltip: `WhatsApp: ${whatsAppStatus}`,
          };
        }
      };
      const whatsAppInfo = getWhatsAppStatusInfo();

      return (
        <Cell className={baseClasses} style={style}>
          <CopyableCell textValue={phoneNumberValue || '-'} type={'phoneNumber'}>
            <span className="inline-flex items-center gap-1.5 min-w-0 max-w-full">
              {whatsAppInfo && (
                <TooltipProvider>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <div className="inline-flex">
                        <MessageCircle
                          className={`h-3.5 w-3.5 ${whatsAppInfo.color} flex-shrink-0`}
                        />
                      </div>
                    </TooltipTrigger>
                    <TooltipContent side="top">{whatsAppInfo.tooltip}</TooltipContent>
                  </Tooltip>
                </TooltipProvider>
              )}
              <span className={cn(textColorClass, 'truncate min-w-0')}>{phoneValue}</span>
            </span>
          </CopyableCell>
        </Cell>
      );

    case 'description':
      const descriptionValue = value || '-';
      const truncatedDescription =
        descriptionValue.length > 50 ? descriptionValue.substring(0, 50) + '...' : descriptionValue;

      const needsTooltip = descriptionValue.length > 20 && descriptionValue !== '-';

      const content = (
        <div className={'flex items-center truncate w-full'}>
          {copyable ? (
            <CopyableCell textValue={descriptionValue}>
              <span className={cn(textColorClass, 'truncate min-w-0')}>{truncatedDescription}</span>
            </CopyableCell>
          ) : (
            <span className={`truncate w-full ${textColorClass}`}>{truncatedDescription}</span>
          )}
        </div>
      );

      return (
        <Cell className={baseClasses} style={style}>
          {needsTooltip ? (
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger asChild>{content}</TooltipTrigger>
                <TooltipContent side="top" className="px-3 py-1.5 max-w-xs">
                  {descriptionValue}
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>
          ) : (
            content
          )}
        </Cell>
      );

    case 'agentBadge': {
      let agentValue = value ? String(value) : '-';
      if (fullData?.environment === 'human_agent') {
        agentValue = 'Human agent';
      }
      if (agentValue === '-') return DefaultCase;
      return (
        <Cell className={baseClasses} style={style}>
          <div className={'flex items-center truncate w-full'}>
            {internalRoute ? (
              <InternalLinkCell internalRoute={internalRoute} textValue={agentValue}>
                <FilterValueBadge value={agentValue} filterKey="agents" />
              </InternalLinkCell>
            ) : (
              <CopyableCell textValue={agentValue}>
                <FilterValueBadge value={agentValue} filterKey="agents" />
              </CopyableCell>
            )}
          </div>
        </Cell>
      );
    }

    case 'text':
      // Safely stringify object values to avoid crashes on circular references
      let textValue: string;
      if (typeof value === 'object' && value !== null) {
        try {
          textValue = JSON.stringify(value);
        } catch (err) {
          // Fallback for circular or complex objects
          textValue = '[Loading]';
        }
      } else {
        textValue = value ? value : '-';
      }
      const textTypographyClass = cellKey === 'name' ? 'text-xs font-medium leading-4' : undefined;

      return (
        <Cell className={baseClasses} style={style}>
          <div className={'flex items-center truncate w-full'}>
            {internalRoute ? (
              <InternalLinkCell internalRoute={internalRoute} textValue={textValue}>
                <span className={cn(textColorClass, textTypographyClass, 'truncate min-w-0')}>
                  {textValue}
                </span>
              </InternalLinkCell>
            ) : isExternalLink ? (
              <ExternalLinkCell linkUrl={textValue}>
                <span className={cn(textColorClass, textTypographyClass, 'truncate min-w-0')}>
                  {textValue}
                </span>
              </ExternalLinkCell>
            ) : (
              <CopyableCell textValue={textValue}>
                <span className={cn(textColorClass, textTypographyClass, 'truncate min-w-0')}>
                  {textValue}
                </span>
              </CopyableCell>
            )}
          </div>
        </Cell>
      );

    case 'date':
      const formattedDate = formatTicketDate(value);
      const originalValue = value ? String(value) : '-';
      const dateStyle: React.CSSProperties = {
        fontFeatureSettings: "'ss11' on, 'cv09' on, 'liga' off, 'calt' off",
      };

      return (
        <Cell className={baseClasses} style={style}>
          <div className="flex items-center">
            {copyable ? (
              <CopyableCell textValue={originalValue}>
                <span
                  className="truncate min-w-0 text-[var(--color-gray-gray-11,#646464)] text-[13px] font-normal leading-4 tabular-nums"
                  style={dateStyle}
                >
                  {formattedDate}
                </span>
              </CopyableCell>
            ) : (
              <div className="truncate w-full">
                <span
                  className="truncate min-w-0 text-[var(--color-gray-gray-11,#646464)] text-[13px] font-normal leading-4 tabular-nums"
                  style={dateStyle}
                >
                  {formattedDate}
                </span>
              </div>
            )}
          </div>
        </Cell>
      );

    case 'status':
      return value ? (
        <Cell className={`align-middle ${baseClasses}`} style={style}>
          <div className="truncate flex items-center">
            <StatusCell
              className="w-[120px] truncate"
              status={value}
              hideBackground={true}
              isSecondary={isSecondary}
            />
          </div>
        </Cell>
      ) : (
        DefaultCase
      );

    case 'resolutionStatus':
      return value ? (
        <Cell className={`align-middle ${baseClasses}`} style={style}>
          <div className="truncate flex items-center">
            <FilterValueBadge value={value} filterKey="resolution_statuses" />
          </div>
        </Cell>
      ) : (
        DefaultCase
      );

    case 'duration':
      const durationValue = formatDuration(value);
      const durationStyle: React.CSSProperties = {
        fontFeatureSettings: "'ss11' on, 'cv09' on, 'liga' off, 'calt' off",
      };

      return (
        <Cell className={baseClasses} style={style}>
          <div className="truncate">
            <span
              className="truncate text-[var(--color-gray-gray-11,#646464)] text-[13px] font-normal leading-4 tabular-nums"
              style={durationStyle}
              title={durationValue}
            >
              {durationValue}
            </span>
          </div>
        </Cell>
      );

    case 'list':
      const listValue = formatList(value);

      return (
        <Cell className={baseClasses} style={style}>
          <div className="truncate">
            <span className={`${contentClasses} ${textColorClass}`} title={listValue}>
              {listValue}
            </span>
          </div>
        </Cell>
      );

    case 'sentiment':
      return value ? (
        <Cell className={`align-middle ${baseClasses}`} style={style}>
          <div className="truncate flex items-center">
            <FilterValueBadge value={value} filterKey="sentiments" />
          </div>
        </Cell>
      ) : (
        DefaultCase
      );

    case 'agentType':
      const upper = typeof value === 'string' ? value.toUpperCase() : value;
      const label =
        upper === AgentType.MULTI_MODAL
          ? 'Multi‑modal'
          : typeof value === 'string'
            ? value.charAt(0).toUpperCase() + value.slice(1).toLowerCase()
            : '-';
      return (
        <Cell className={`align-middle ${baseClasses}`} style={style}>
          <div className="truncate flex items-center">
            <FilterValueBadge value={label} filterKey="agent_type" />
          </div>
        </Cell>
      );

    case 'actions':
      if (value && typeof value === 'object') {
        return (
          <Cell className={`${baseClasses} text-right pr-4`} style={style}>
            <div className="flex justify-end">
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-7 w-7 p-0"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <DotsIcon
                      width={12}
                      height={12}
                      stroke="currentColor"
                      fill="currentColor"
                      className="text-secondary"
                    />
                    <span className="sr-only">Open menu</span>
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  {value.onDuplicate && (
                    <DropdownMenuItem onClick={value.onDuplicate}>
                      <WithIcon icon={<Copy />}>{value.duplicateText || 'Duplicate'}</WithIcon>
                    </DropdownMenuItem>
                  )}
                  {value.onActivate && (
                    <DropdownMenuItem onClick={value.onActivate}>
                      <WithIcon icon={<Play />}>{value.activateText || 'Activate'}</WithIcon>
                    </DropdownMenuItem>
                  )}
                  {value.onDeactivate && (
                    <DropdownMenuItem onClick={value.onDeactivate}>
                      <WithIcon icon={<Pause />}>{value.deactivateText || 'Deactivate'}</WithIcon>
                    </DropdownMenuItem>
                  )}
                  {value.onEdit && (
                    <DropdownMenuItem onClick={value.onEdit}>
                      <WithIcon icon={<Edit />}>{value.editText || 'Edit'}</WithIcon>
                    </DropdownMenuItem>
                  )}
                  {value.onView && (
                    <DropdownMenuItem onClick={value.onView}>
                      <WithIcon icon={<Ticket />}>{value.viewText || 'View'}</WithIcon>
                    </DropdownMenuItem>
                  )}
                  {value.onRegisterWhatsApp && (
                    <DropdownMenuItem onClick={value.onRegisterWhatsApp}>
                      <WithIcon icon={<MessageCircle />}>
                        {value.registerWhatsAppText || 'Register as WhatsApp Sender'}
                      </WithIcon>
                    </DropdownMenuItem>
                  )}
                  {value.onDelete && (
                    <DropdownMenuItem className="text-red-600" onClick={value.onDelete}>
                      <WithIcon icon={<Trash2 />}>{value.deleteText || 'Delete'}</WithIcon>
                    </DropdownMenuItem>
                  )}
                </DropdownMenuContent>
              </DropdownMenu>
            </div>
          </Cell>
        );
      }
      return DefaultCase;

    default:
      return DefaultCase;
  }
};

export type TicketCellContentProps = Omit<
  TicketCellProps,
  'rowIndex' | 'columnIndex' | 'style' | 'width' | 'isFirstCell'
>;

export const TicketCellContent = (props: TicketCellContentProps) => (
  <TicketCell {...props} rowIndex={0} columnIndex={0} noWrapper />
);
