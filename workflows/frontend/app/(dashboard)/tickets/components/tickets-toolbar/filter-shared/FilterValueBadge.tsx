import React from 'react';
import { Check } from 'lucide-react';
import { formatLabel } from './constants';
import ArrowPerspDoorOutIcon from '@/app/components/icons/nucleo/outline/arrow-persp-door-out';
import ArrowsOppositeDirectionXIcon from '@/app/components/icons/nucleo/outline/arrows-opposite-direction-x';
import CircleDottedIcon from '@/app/components/icons/nucleo/outline/circle-dotted';
import TriangleWarningIcon from '@/app/components/icons/nucleo/outline/triangle-warning';

const TEXT_STYLE = { fontFeatureSettings: "'cv09' 1, 'ss11' 1, 'calt' 0, 'liga' 0" };

const SENTIMENT_CONFIG: Record<
  string,
  { level: number; bg: string; text: string; activeBar: string; inactiveBar: string }
> = {
  unhappy: {
    level: 2,
    bg: 'rgba(255,0,128,0.09)',
    text: 'rgba(89,0,58,0.93)',
    activeBar: 'rgba(200,0,127,0.75)',
    inactiveBar: 'rgba(234,0,117,0.14)',
  },
  neutral: {
    level: 3,
    bg: 'rgba(255,200,0,0.24)',
    text: 'rgba(44,30,0,0.87)',
    activeBar: 'rgba(201,138,0,0.73)',
    inactiveBar: 'rgba(255,196,0,0.37)',
  },
  happy: {
    level: 4,
    bg: 'rgba(0,179,238,0.12)',
    text: 'rgba(0,57,70,0.95)',
    activeBar: '#60b3d7',
    inactiveBar: 'rgba(0,174,228,0.18)',
  },
  very_happy: {
    level: 5,
    bg: 'rgba(0,200,160,0.13)',
    text: 'rgba(0,49,41,0.94)',
    activeBar: '#12a594',
    inactiveBar: 'rgba(0,200,160,0.18)',
  },
};

const ICON_SIZE = 12;

const STATUS_CONFIG: Record<string, { label: string; className: string; icon: React.ReactNode }> = {
  abandoned: {
    label: 'Abandoned',
    className: 'bg-[rgba(19,0,255,0.05)] text-[rgba(12,0,67,0.85)]',
    icon: (
      <ArrowPerspDoorOutIcon
        width={ICON_SIZE}
        height={ICON_SIZE}
        stroke="currentColor"
        strokewidth={1.5}
      />
    ),
  },
  resolved: {
    label: 'Resolved',
    className: 'bg-[rgba(0,200,160,0.13)] text-[rgba(0,49,41,0.94)]',
    icon: <Check className="size-3" strokeWidth={2} />,
  },
  transferred: {
    label: 'Transferred',
    className: 'bg-[rgba(255,0,128,0.09)] text-[#651249]',
    icon: (
      <ArrowsOppositeDirectionXIcon
        width={ICON_SIZE}
        height={ICON_SIZE}
        stroke="currentColor"
        strokewidth={1.5}
      />
    ),
  },
  not_applicable: {
    label: 'N/A',
    className: 'bg-[rgba(0,0,0,0.06)] text-[rgba(0,0,0,0.87)]',
    icon: <CircleDottedIcon width={ICON_SIZE} height={ICON_SIZE} fill="currentColor" />,
  },
  unresolved: {
    label: 'Unresolved',
    className: 'bg-[rgba(245,43,0,0.09)] text-[#5c271f]',
    icon: (
      <TriangleWarningIcon
        width={ICON_SIZE}
        height={ICON_SIZE}
        stroke="currentColor"
        fill="currentColor"
        strokewidth={1.5}
      />
    ),
  },
};

const SENTIMENT_BAR_COUNT = 5;

interface FilterValueBadgeProps {
  value: string;
  filterKey: string;
}

export const FilterValueBadge: React.FC<FilterValueBadgeProps> = ({ value, filterKey }) => {
  const formatted = formatLabel(value);

  if (filterKey === 'resolution_statuses') {
    const lower = value.toLowerCase();
    const config = STATUS_CONFIG[lower];
    if (config) {
      return (
        <span
          title={config.label}
          className={`flex items-center gap-2 h-[18px] px-1.5 py-[3px] rounded-[6px] text-xs font-medium leading-4 max-w-[160px] overflow-hidden ${config.className}`}
          style={TEXT_STYLE}
        >
          {config.icon}
          <span className="truncate min-w-0">{config.label}</span>
        </span>
      );
    }
  }

  if (filterKey === 'sentiments') {
    const config = SENTIMENT_CONFIG[value.toLowerCase()];
    if (config) {
      return (
        <span
          title={formatted}
          className="flex items-center gap-1.5 h-[18px] px-1.5 py-0.5 rounded text-xs font-medium leading-4 max-w-[160px] overflow-hidden"
          style={{ ...TEXT_STYLE, backgroundColor: config.bg, color: config.text }}
        >
          <span className="flex items-center gap-px h-3">
            {Array.from({ length: SENTIMENT_BAR_COUNT }).map((_, i) => (
              <span
                key={i}
                className="w-0.5 h-full rounded-[0.75px]"
                style={{
                  backgroundColor: i < config.level ? config.activeBar : config.inactiveBar,
                }}
              />
            ))}
          </span>
          <span className="truncate min-w-0">{formatted}</span>
        </span>
      );
    }
  }

  return (
    <span
      title={formatted}
      className="inline-block h-[18px] px-1.5 py-0.5 rounded-[6px] bg-black/[0.06] text-[12px] font-medium leading-4 text-[#202020] max-w-[160px] truncate"
      style={TEXT_STYLE}
    >
      {formatted}
    </span>
  );
};
