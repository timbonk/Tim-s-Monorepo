'use client';

import React, { useCallback, useEffect, useRef, useState } from 'react';
import CaretRightIcon from '@/app/components/icons/nucleo/fill/caret-right';
import { format } from 'date-fns';
import { DateRange } from 'react-day-picker';
import { Calendar } from '@/components/ui/calendar';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import { cn } from '@/lib/utils';
import {
  TOOLBAR_ELEVATION_SHADOW as ELEVATION_1_SHADOW,
  DROPDOWN_ELEVATION_SHADOW as ELEVATION_3_SHADOW,
} from '../constants';
import { TimeInputField } from './TimeInputField';

export type XtdPeriod = 'mtd' | 'qtd' | 'ytd' | 'custom';

const textStyle: React.CSSProperties = {
  fontFeatureSettings: "'cv09' on, 'ss11' on, 'calt' off, 'liga' off",
};

const labelStyle: React.CSSProperties = {
  fontFeatureSettings: "'calt' off, 'liga' off",
};

interface XtdDropdownProps {
  onSelectPeriod: (period: XtdPeriod) => void;
  onCustomApply: (startDate: Date, endDate: Date) => void;
  onClose: () => void;
  selectedPeriod?: XtdPeriod;
  customStartDate?: Date | null;
  customEndDate?: Date | null;
}

const PERIOD_OPTIONS: { label: string; value: XtdPeriod }[] = [
  { label: 'Month to date', value: 'mtd' },
  { label: 'Quarter to date', value: 'qtd' },
  { label: 'Year to date', value: 'ytd' },
];

function to24Hour(hour12: number, amPm: 'AM' | 'PM'): number {
  if (amPm === 'AM') return hour12 === 12 ? 0 : hour12;
  return hour12 === 12 ? 12 : hour12 + 12;
}

export const XtdDropdown: React.FC<XtdDropdownProps> = ({
  onSelectPeriod,
  onCustomApply,
  onClose,
  selectedPeriod,
  customStartDate,
  customEndDate,
}) => {
  const [customOpen, setCustomOpen] = useState(false);
  const hoverTriggerRef = useRef(false);
  const hoverContentRef = useRef(false);
  const closeTimerRef = useRef<ReturnType<typeof setTimeout>>();

  const scheduleClose = useCallback(() => {
    clearTimeout(closeTimerRef.current);
    closeTimerRef.current = setTimeout(() => {
      if (!hoverTriggerRef.current && !hoverContentRef.current) {
        setCustomOpen(false);
      }
    }, 150);
  }, []);

  const [dateRange, setDateRange] = useState<DateRange | undefined>(
    customStartDate && customEndDate ? { from: customStartDate, to: customEndDate } : undefined,
  );

  const [includeTime, setIncludeTime] = useState(false);
  const [startHour, setStartHour] = useState(12);
  const [startMinute, setStartMinute] = useState(0);
  const [startAmPm, setStartAmPm] = useState<'AM' | 'PM'>('AM');
  const [endHour, setEndHour] = useState(11);
  const [endMinute, setEndMinute] = useState(59);
  const [endAmPm, setEndAmPm] = useState<'AM' | 'PM'>('PM');

  useEffect(() => {
    if (customStartDate && customEndDate) {
      setDateRange({ from: customStartDate, to: customEndDate });
    }
  }, [customStartDate, customEndDate]);

  useEffect(() => {
    if (selectedPeriod === 'custom') {
      const frame = requestAnimationFrame(() => {
        setCustomOpen(true);
      });
      return () => cancelAnimationFrame(frame);
    }
    return undefined;
  }, [selectedPeriod]);

  const handlePeriodClick = (period: XtdPeriod) => {
    setCustomOpen(false);
    onSelectPeriod(period);
    onClose();
  };

  const handleApply = () => {
    if (dateRange?.from && dateRange?.to) {
      const start = new Date(dateRange.from);
      const end = new Date(dateRange.to);

      if (includeTime) {
        start.setHours(to24Hour(startHour, startAmPm), startMinute, 0, 0);
        end.setHours(to24Hour(endHour, endAmPm), endMinute, 59, 999);
      } else {
        start.setHours(0, 0, 0, 0);
        end.setHours(23, 59, 59, 999);
      }

      onCustomApply(start, end);
      setCustomOpen(false);
      onClose();
    }
  };

  const handleClear = () => {
    setDateRange(undefined);
    setIncludeTime(false);
    setStartHour(12);
    setStartMinute(0);
    setStartAmPm('AM');
    setEndHour(11);
    setEndMinute(59);
    setEndAmPm('PM');
  };

  return (
    <div
      className="flex flex-col gap-2 w-[200px] pt-2 pb-1 bg-[#fcfcfc] rounded-lg overflow-clip"
      style={{ boxShadow: ELEVATION_3_SHADOW }}
    >
      <div className="flex items-center h-5 px-3 py-1.5">
        <span
          className="text-[10px] font-normal leading-3 text-[#8d8d8d] uppercase font-mono tracking-[0.08em]"
          style={labelStyle}
        >
          Select period
        </span>
      </div>

      <div className="flex flex-col gap-2 px-1">
        {PERIOD_OPTIONS.map((period) => (
          <button
            key={period.value}
            type="button"
            onClick={() => handlePeriodClick(period.value)}
            className={cn(
              'flex items-center gap-3 h-7 px-2 py-1.5 rounded-lg text-[12px] font-medium leading-4 text-[#202020] transition-colors hover:bg-black/[0.06]',
              selectedPeriod === period.value && 'bg-black/[0.06]',
            )}
            style={textStyle}
          >
            {period.label}
          </button>
        ))}
      </div>

      <div className="flex items-center justify-center h-1 shrink-0">
        <div
          className="w-full border-b border-black/[0.09]"
          style={{ borderBottomWidth: '0.75px' }}
        />
      </div>

      <div className="px-1">
        <Popover open={customOpen} onOpenChange={setCustomOpen}>
          <PopoverTrigger asChild>
            <button
              type="button"
              onMouseEnter={() => {
                hoverTriggerRef.current = true;
                clearTimeout(closeTimerRef.current);
                setCustomOpen(true);
              }}
              onMouseLeave={() => {
                hoverTriggerRef.current = false;
                scheduleClose();
              }}
              className={cn(
                'flex items-center gap-3 w-full h-7 px-2 py-1.5 rounded-lg text-[12px] font-medium leading-4 text-[#202020] transition-colors hover:bg-black/[0.06]',
                (selectedPeriod === 'custom' || customOpen) && 'bg-black/[0.06]',
              )}
              style={textStyle}
            >
              <span className="flex-1 text-left">Custom period</span>
              <CaretRightIcon
                width={8}
                height={8}
                fill="currentColor"
                className="shrink-0 text-[#8d8d8d]"
              />
            </button>
          </PopoverTrigger>
          <PopoverContent
            side="right"
            align="start"
            sideOffset={8}
            className="w-auto p-0 rounded-[14px] border-none bg-[#f9f9f9] overflow-clip"
            style={{ boxShadow: ELEVATION_3_SHADOW }}
            onMouseEnter={() => {
              hoverContentRef.current = true;
              clearTimeout(closeTimerRef.current);
            }}
            onMouseLeave={() => {
              hoverContentRef.current = false;
              scheduleClose();
            }}
            onOpenAutoFocus={(e) => e.preventDefault()}
            onCloseAutoFocus={(e) => e.preventDefault()}
          >
            <div className="flex items-center gap-3 bg-[#fcfcfc] px-2 py-3 border-b border-black/[0.09]">
              <div className="flex items-center gap-3 px-2">
                <span
                  className="text-[12px] font-normal leading-4 text-[#646464]"
                  style={labelStyle}
                >
                  Start
                </span>
                <div
                  className="flex items-center h-7 w-[120px] px-2.5 py-1.5 rounded-lg bg-[#fcfcfc] overflow-clip"
                  style={{ boxShadow: ELEVATION_1_SHADOW }}
                >
                  <span
                    className="text-[12px] font-normal leading-4 text-[#202020] font-mono"
                    style={labelStyle}
                  >
                    {dateRange?.from ? format(dateRange.from, 'MM/dd/yyyy') : 'MM/DD/YYYY'}
                  </span>
                </div>
              </div>
              <div className="flex items-center gap-3 px-2">
                <span
                  className="text-[12px] font-normal leading-4 text-[#646464]"
                  style={labelStyle}
                >
                  End
                </span>
                <div
                  className="flex items-center h-7 w-[120px] px-2.5 py-1.5 rounded-lg bg-[#fcfcfc] overflow-clip"
                  style={{ boxShadow: ELEVATION_1_SHADOW }}
                >
                  <span
                    className="text-[12px] font-normal leading-4 text-[#202020] font-mono"
                    style={labelStyle}
                  >
                    {dateRange?.to ? format(dateRange.to, 'MM/dd/yyyy') : 'MM/DD/YYYY'}
                  </span>
                </div>
              </div>
            </div>

            <Calendar
              mode="range"
              selected={dateRange}
              onSelect={setDateRange}
              numberOfMonths={2}
              defaultMonth={dateRange?.from || new Date()}
              className="p-0 bg-transparent rounded-none"
              classNames={{
                months: 'flex flex-row space-y-0',
                month: 'space-y-0 p-3',
                caption: 'flex justify-center pt-1 relative items-center h-8 px-[1px]',
                caption_label: 'text-[14px] font-medium leading-4 text-[#202020]',
                nav: 'space-x-1 flex items-center',
                nav_button:
                  'inline-flex items-center justify-center size-6 bg-[#fcfcfc] rounded-[6px] p-0 hover:opacity-80 shadow-[0px_0px_0px_0.75px_rgba(0,0,0,0.1),0px_2px_3px_-2px_rgba(0,0,0,0.1),0px_3px_12px_-4px_rgba(0,0,0,0.1),0px_4px_16px_-8px_rgba(0,0,0,0.1)]',
                nav_button_previous: 'absolute left-1',
                nav_button_next: 'absolute right-1',
                table: 'w-full border-collapse',
                head_row: 'flex',
                head_cell:
                  'flex items-center justify-center size-9 p-1 text-[12px] font-normal leading-4 text-[#cecece]',
                row: 'flex w-full',
                cell: cn(
                  'relative p-0 text-center text-[12px] focus-within:relative focus-within:z-20',
                  '[&:has([aria-selected])]:bg-black/[0.06]',
                  '[&:has([aria-selected].day-outside)]:bg-black/[0.03]',
                  '[&:has(>.day-range-end)]:rounded-r-full [&:has(>.day-range-start)]:rounded-l-full',
                  'first:[&:has([aria-selected])]:rounded-l-full last:[&:has([aria-selected])]:rounded-r-full',
                ),
                day: 'inline-flex items-center justify-center size-9 p-1 font-mono text-[12px] font-normal leading-4 text-center aria-selected:opacity-100 hover:bg-black/[0.04] rounded-full transition-colors',
                day_range_start: 'day-range-start',
                day_range_end: 'day-range-end',
                day_selected: 'text-[#202020]',
                day_today:
                  'bg-black text-[#fcfcfc] rounded-full hover:bg-black hover:text-[#fcfcfc] focus:bg-black focus:text-[#fcfcfc]',
                day_outside:
                  'day-outside text-[#cecece] opacity-100 aria-selected:text-[#cecece] aria-selected:opacity-100',
                day_disabled: 'text-[#cecece] opacity-50',
                day_range_middle: 'aria-selected:bg-transparent aria-selected:text-[#202020]',
                day_hidden: 'invisible',
              }}
              components={{
                IconLeft: () => (
                  <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
                    <path
                      d="M7.5 2.5L4 6L7.5 9.5"
                      stroke="#202020"
                      strokeWidth="1.25"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                ),
                IconRight: () => (
                  <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
                    <path
                      d="M4.5 2.5L8 6L4.5 9.5"
                      stroke="#202020"
                      strokeWidth="1.25"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                ),
              }}
            />

            <div className="flex flex-col gap-3 px-4 py-3 border-t border-black/[0.09]">
              <button
                type="button"
                onClick={() => setIncludeTime((v) => !v)}
                className="flex items-center gap-2.5 cursor-pointer select-none"
              >
                <div
                  className={cn(
                    'flex items-center justify-center size-[18px] rounded-[5px] shrink-0 transition-colors',
                    includeTime ? 'bg-[#202020]' : 'bg-[#fcfcfc]',
                  )}
                  style={{ boxShadow: ELEVATION_1_SHADOW }}
                >
                  {includeTime && (
                    <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
                      <path
                        d="M2.5 6L5 8.5L9.5 4"
                        stroke="white"
                        strokeWidth="1.5"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                    </svg>
                  )}
                </div>
                <span
                  className="text-[13px] font-medium leading-4 text-[#202020]"
                  style={textStyle}
                >
                  Include time
                </span>
              </button>

              {includeTime && (
                <>
                  <div className="flex items-center gap-3">
                    <TimeInputField
                      hour={startHour}
                      minute={startMinute}
                      amPm={startAmPm}
                      onHourChange={setStartHour}
                      onMinuteChange={setStartMinute}
                      onAmPmChange={setStartAmPm}
                    />
                    <span
                      className="text-[12px] font-normal text-[#646464] shrink-0"
                      style={labelStyle}
                    >
                      to
                    </span>
                    <TimeInputField
                      hour={endHour}
                      minute={endMinute}
                      amPm={endAmPm}
                      onHourChange={setEndHour}
                      onMinuteChange={setEndMinute}
                      onAmPmChange={setEndAmPm}
                    />
                  </div>
                </>
              )}
            </div>

            <div className="flex items-center justify-end gap-2 bg-[#fcfcfc] p-3 border-t border-black/[0.09]">
              <button
                type="button"
                onClick={handleClear}
                className="px-3 py-0.5 rounded-[20px] text-[13px] font-normal leading-6 text-black/[0.45] hover:text-black/[0.65] transition-colors"
              >
                Clear
              </button>
              <button
                type="button"
                onClick={handleApply}
                disabled={!dateRange?.from || !dateRange?.to}
                className={cn(
                  'h-7 px-3 py-0.5 rounded-[20px] text-[13px] font-medium leading-3 transition-colors',
                  dateRange?.from && dateRange?.to
                    ? 'bg-black text-[#fcfcfc] hover:bg-black/90'
                    : 'bg-black/30 text-[#fcfcfc]/60 cursor-not-allowed',
                )}
              >
                Apply
              </button>
            </div>
          </PopoverContent>
        </Popover>
      </div>
    </div>
  );
};
