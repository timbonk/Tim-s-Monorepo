import React from 'react';
import { Layout } from 'react-grid-layout';
import { Chart, ChartFilter } from '@/app/utils/charts';
import { cn } from '@/lib/utils';
import { GlobalTicketFilter, TicketMedium } from '../../types';
import {
  CheckCheck,
  HeartPulse,
  XCircle,
  Gauge,
  Timer,
  PhoneCall,
  PhoneForwarded,
  PhoneMissed,
  MailOpen,
  MailCheck,
  MessageCircleMore,
  MessageSquare,
  MessageSquareShare,
  MessageSquareX,
  Voicemail,
} from 'lucide-react';

export const CustomResizeHandle = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement>
>((props, ref) => (
  <div
    ref={ref}
    {...props}
    className={cn(
      'cursor-nwse-resize absolute right-[-5px] bottom-[-5px] w-4 h-4 z-10 hidden lg:block',
      props.className,
    )}
  >
    <div className="w-2 h-2">
      <div className={cn('h-full rounded-full border-border border')} />
    </div>
  </div>
));
CustomResizeHandle.displayName = 'CustomResizeHandle';

export const ROW_SIZE = 100;

export const getChartHeight = (layoutItem?: Pick<Layout, 'h'>): number =>
  (layoutItem?.h || 3) * ROW_SIZE - 190;

export const SMALL_DASHBOARD_TYPES: Set<Chart['type']> = new Set([
  'percentage',
  'total',
  'average',
  'p50',
  'p90',
  'p95',
] as Chart['type'][]);

export const MEDIUM_DASHBOARD_TYPES: Set<Chart['type']> = new Set(['insights'] as Chart['type'][]);

// Visual chart types with content (chart + legend) that need adequate vertical space
export const VISUAL_CHART_TYPES: Set<Chart['type']> = new Set([
  'pie',
  'line',
  'bar',
  'column',
] as Chart['type'][]);

const STAT_VISUALS_CONFIG = [
  // SMS success icon
  {
    condition: (filter: ChartFilter, ticket_medium?: TicketMedium) =>
      filter.field === 'sms_success',
    visuals: {
      icon: <MessageSquare className="text-white" size={24} />,
      bg: 'bg-gradient-to-br from-green-500/40 to-green-500/60',
    },
  },
  // Voicemail status icon
  {
    condition: (filter: ChartFilter, ticket_medium?: TicketMedium) =>
      filter.field === 'status' && ['voicemail'].some((value) => filter.values.includes(value)),
    visuals: {
      icon: <Voicemail className="text-white" size={24} />,
      bg: 'bg-gradient-to-br from-purple-500/40 to-purple-500/60',
    },
  },
  // Email ticket ONLY icons
  {
    condition: (filter: ChartFilter, ticket_medium?: TicketMedium) =>
      ticket_medium === TicketMedium.EMAIL &&
      filter.field === 'status' &&
      ['processing', 'pending'].some((value) => filter.values.includes(value)),
    visuals: {
      icon: <MailOpen className="text-white" size={24} />,
      bg: 'bg-gradient-to-br from-blue-500/40 to-blue-500/60',
    },
  },
  {
    condition: (filter: ChartFilter, ticket_medium?: TicketMedium) =>
      ticket_medium === TicketMedium.EMAIL &&
      filter.field === 'status' &&
      ['closed'].some((value) => filter.values.includes(value)),
    visuals: {
      icon: <MailCheck className="text-white" size={24} />,
      bg: 'bg-gradient-to-br from-green-500/40 to-green-500/60',
    },
  },
  // Chat ticket ONLY icons
  {
    condition: (filter: ChartFilter, ticket_medium?: TicketMedium) =>
      ticket_medium === TicketMedium.CHAT &&
      filter.field === 'status' &&
      ['started'].some((value) => filter.values.includes(value)),
    visuals: {
      icon: <MessageCircleMore className="text-white" size={24} />,
      bg: 'bg-gradient-to-br from-blue-500/40 to-blue-500/60',
    },
  },
  // Chat ticket ONLY icons
  {
    condition: (filter: ChartFilter, ticket_medium?: TicketMedium) =>
      ticket_medium === TicketMedium.CHAT &&
      ((filter.field === 'status' &&
        ['transferred'].some((value) => filter.values.includes(value))) ||
        (filter.field === 'resolution_status' &&
          ['transferred'].some((value) => filter.values.includes(value)))),
    visuals: {
      icon: <MessageSquareShare className="text-white" size={24} />,
      bg: 'bg-gradient-to-br from-orange-500/40 to-orange-500/60',
    },
  },
  {
    condition: (filter: ChartFilter, ticket_medium?: TicketMedium) =>
      ticket_medium === TicketMedium.CHAT &&
      filter.field === 'resolution_status' &&
      ['abandoned'].some((value) => filter.values.includes(value)),
    visuals: {
      icon: <MessageSquareX className="text-white" size={24} />,
      bg: 'bg-gradient-to-br from-purple-500/40 to-purple-500/60',
    },
  },
  // Voice ticket ONLY icons
  {
    condition: (filter: ChartFilter, ticket_medium?: TicketMedium) =>
      ticket_medium === TicketMedium.VOICE &&
      ((filter.field === 'status' &&
        ['transferred'].some((value) => filter.values.includes(value))) ||
        (filter.field === 'resolution_status' &&
          ['transferred'].some((value) => filter.values.includes(value)))),
    visuals: {
      icon: <PhoneForwarded className="text-white" size={24} />,
      bg: 'bg-gradient-to-br from-orange-500/40 to-orange-500/60',
    },
  },
  {
    condition: (filter: ChartFilter, ticket_medium?: TicketMedium) =>
      ticket_medium === TicketMedium.VOICE &&
      filter.field === 'resolution_status' &&
      ['abandoned'].some((value) => filter.values.includes(value)),
    visuals: {
      icon: <PhoneMissed className="text-white" size={24} />,
      bg: 'bg-gradient-to-br from-purple-500/40 to-purple-500/60',
    },
  },
  {
    condition: (filter: ChartFilter, ticket_medium?: TicketMedium) =>
      ticket_medium === TicketMedium.VOICE &&
      filter.field === 'status' &&
      ['started'].some((value) => filter.values.includes(value)),
    visuals: {
      icon: <PhoneCall className="text-white" size={24} />,
      bg: 'bg-gradient-to-br from-blue-500/40 to-blue-500/60',
    },
  },
  // General icons
  {
    condition: (filter: ChartFilter, ticket_medium?: TicketMedium) =>
      (filter.field === 'status' &&
        ['agent_ended', 'user_ended'].some((value) => filter.values.includes(value))) ||
      (filter.field === 'resolution_status' &&
        ['resolved'].some((value) => filter.values.includes(value))),
    visuals: {
      icon: <CheckCheck className="text-white" size={24} />,
      bg: 'bg-gradient-to-br from-green-500/40 to-green-500/60',
    },
  },
  {
    condition: (filter: ChartFilter, ticket_medium?: TicketMedium) =>
      filter.field === 'health_status',
    visuals: {
      icon: <HeartPulse className="text-white" size={24} />,
      bg: 'bg-gradient-to-br from-green-500/40 to-green-500/60',
    },
  },
  {
    condition: (filter: ChartFilter, ticket_medium?: TicketMedium) =>
      filter.field === 'api_status' && ['failure'].some((value) => filter.values.includes(value)),
    visuals: {
      icon: <XCircle className="text-white" size={24} />,
      bg: 'bg-gradient-to-br from-red-500/40 to-red-500/60',
    },
  },
  {
    condition: (filter: ChartFilter, ticket_medium?: TicketMedium) => filter.field === 'api_name',
    visuals: {
      icon: <Gauge className="text-white" size={24} />,
      bg: 'bg-gradient-to-br from-yellow-500/40 to-yellow-500/60',
    },
  },
  {
    condition: (filter: ChartFilter, ticket_medium?: TicketMedium) =>
      filter.field === 'duration_seconds',
    visuals: {
      icon: <Timer className="text-white" size={24} />,
      bg: 'bg-gradient-to-br from-blue-500/40 to-blue-500/60',
    },
  },
  {
    condition: (filter: ChartFilter, ticket_medium?: TicketMedium) =>
      filter.field === 'average_latency' || filter.field === 'p95_latency',
    visuals: {
      icon: <Gauge className="text-white" size={24} />,
      bg: 'bg-gradient-to-br from-indigo-500/40 to-indigo-500/60',
    },
  },
] as const;

export const getStatSummaryVisuals = (
  filters: ChartFilter[],
  globalTicketFilter: GlobalTicketFilter,
) => {
  if (!filters) return null;

  for (const filter of filters) {
    const config = STAT_VISUALS_CONFIG.find((config) =>
      config.condition(filter, globalTicketFilter.ticket_medium),
    );
    if (config) {
      return config.visuals;
    }
  }

  return null;
};
