'use client';

import * as React from 'react';
import { format } from 'date-fns';
import { Calendar as CalendarIcon, ChevronDown, Search } from 'lucide-react';
import { DateRange } from 'react-day-picker';
import { useState } from 'react';

import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Calendar } from '@/components/ui/calendar';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import { Input } from '@/components/ui/input';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuTrigger,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
} from '@/components/ui/dropdown-menu';
import { ScrollArea } from '@/components/ui/scroll-area';
import { DropdownSkeleton } from './dropdown-skeleton';
import { dateRangeLookbackList } from '@/lists/pickers/dateRangeLookbackList';
import { BodySmall } from '../typography/brand';

// Add styles to hide scrollbars
const scrollbarStyles = `
  .hide-scrollbar::-webkit-scrollbar {
    display: none;
  }
  .hide-scrollbar {
    -ms-overflow-style: none;
    scrollbar-width: none;
  }
`;

interface DatePickerDemoProps {
  dateRange?: string;
  fromDate: Date | null;
  toDate: Date | null;
  setFromDate: (date: Date | null) => void;
  setToDate: (date: Date | null) => void;
  handleDateRangeChange: (value: DateRangeValue) => void;
  allowedDateRanges?: DateRangeValue[];
  showSearch?: boolean;
  isLoading?: boolean;
}

export enum DateRangeValue {
  NONE = 'none',
  LAST_1_HOUR = 'last1hour',
  LAST_6_HOURS = 'last6hours',
  LAST_1_DAY = 'last1day',
  LAST_1_WEEK = 'last1week',
  LAST_1_MONTH = 'last1month',
  CUSTOM = 'custom',
}

const DEFAULT_ALLOWED_DATE_RANGES: DateRangeValue[] = [
  DateRangeValue.NONE,
  ...(dateRangeLookbackList as DateRangeValue[]),
];

const QUICK_TIME_OPTIONS = [
  { label: 'Last 30 minutes', hours: 0, minutes: 30 },
  { label: 'Last 1 hour', hours: 1, minutes: 0 },
  { label: 'Last 2 hours', hours: 2, minutes: 0 },
  { label: 'Last 3 hours', hours: 3, minutes: 0 },
  { label: 'Last 6 hours', hours: 6, minutes: 0 },
  { label: 'Last 12 hours', hours: 12, minutes: 0 },
  { label: 'Last 18 hours', hours: 18, minutes: 0 },
  { label: 'Last 2 days', hours: 48, minutes: 0 },
  { label: 'Last 3 days', hours: 72, minutes: 0 },
  { label: 'Last 5 days', hours: 120, minutes: 0 },
  { label: 'Last 2 weeks', hours: 336, minutes: 0 },
];

interface TimePickerProps {
  selectedHour: number;
  selectedMinute: number;
  onHourChange: (hour: number) => void;
  onMinuteChange: (minute: number) => void;
}

const TimePicker = ({
  selectedHour,
  selectedMinute,
  onHourChange,
  onMinuteChange,
}: TimePickerProps) => {
  const hours = Array.from({ length: 24 }, (_, i) => i);
  const minutes = Array.from({ length: 60 }, (_, i) => i);

  const scrollToElement = (element: HTMLElement) => {
    element.scrollIntoView({
      behavior: 'smooth',
      block: 'center',
      inline: 'center',
    });
  };

  const handleHourClick = (hour: number, element: HTMLElement) => {
    onHourChange(hour);
    scrollToElement(element);
  };

  const handleMinuteClick = (minute: number, element: HTMLElement) => {
    onMinuteChange(minute);
    scrollToElement(element);
  };

  return (
    <>
      <style>{scrollbarStyles}</style>
      <div className="flex items-center space-x-2">
        {/* Hours */}
        <div className="flex flex-col items-center">
          <div className="text-xs text-secondary mb-1">Hour</div>
          <ScrollArea className="h-32 w-12 hide-scrollbar">
            <div className="space-y-1 border-r px-2">
              {hours.map((hour) => (
                <div
                  key={hour}
                  className={cn(
                    'text-center py-1 px-1 rounded cursor-pointer text-sm transition-colors w-full',
                    selectedHour === hour ? 'text-primary' : 'hover:text-primary text-secondary',
                  )}
                  onClick={(e) => handleHourClick(hour, e.currentTarget)}
                >
                  {hour.toString().padStart(2, '0')}
                </div>
              ))}
            </div>
          </ScrollArea>
        </div>

        {/* Minutes */}
        <div className="flex flex-col items-center">
          <div className="text-xs text-secondary mb-1">Minute</div>
          <ScrollArea className="h-32 w-12 hide-scrollbar">
            <div className="space-y-1">
              {minutes.map((minute) => (
                <div
                  key={minute}
                  className={cn(
                    'text-center py-1 px-2 rounded cursor-pointer text-sm transition-colors w-full',
                    selectedMinute === minute
                      ? 'text-primary'
                      : 'hover:text-primary text-secondary',
                  )}
                  onClick={(e) => handleMinuteClick(minute, e.currentTarget)}
                >
                  {minute.toString().padStart(2, '0')}
                </div>
              ))}
            </div>
          </ScrollArea>
        </div>
      </div>
    </>
  );
};

export const DatePickerDemo = ({
  dateRange,
  fromDate,
  toDate,
  handleDateRangeChange,
  setFromDate,
  setToDate,
  allowedDateRanges = DEFAULT_ALLOWED_DATE_RANGES,
  showSearch = true,
  isLoading = false,
}: DatePickerDemoProps) => {
  const [date, setDate] = React.useState<DateRange | undefined>({
    from: fromDate || undefined,
    to: toDate || undefined,
  });
  const [searchQuery, setSearchQuery] = useState('');
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [calendarOpen, setCalendarOpen] = useState(false);

  // Time state for from date
  const [fromHour, setFromHour] = useState(() => fromDate?.getHours() || 0);
  const [fromMinute, setFromMinute] = useState(() => fromDate?.getMinutes() || 0);

  // Time state for to date
  const [toHour, setToHour] = useState(() => toDate?.getHours() || 0);
  const [toMinute, setToMinute] = useState(() => toDate?.getMinutes() || 0);

  const filteredRanges = allowedDateRanges.filter((range) =>
    range.toLowerCase().includes(searchQuery.toLowerCase()),
  );

  const handleSelectChange = (value: DateRangeValue) => {
    handleDateRangeChange(value);
    if (value !== DateRangeValue.CUSTOM) {
      setDate(undefined);
    }
  };

  const updateDateWithTime = (date: Date | null, hour: number, minute: number) => {
    if (!date) return null;
    const newDate = new Date(date);
    newDate.setHours(hour, minute, 0, 0);
    return newDate;
  };

  const handleFromTimeChange = (hour: number, minute: number) => {
    setFromHour(hour);
    setFromMinute(minute);
    const updatedDate = updateDateWithTime(date?.from || fromDate, hour, minute);
    if (updatedDate) {
      setFromDate(updatedDate);
      setDate((prev) => (prev ? { ...prev, from: updatedDate } : undefined));
    }
  };

  const handleToTimeChange = (hour: number, minute: number) => {
    setToHour(hour);
    setToMinute(minute);
    const updatedDate = updateDateWithTime(date?.to || toDate, hour, minute);
    if (updatedDate) {
      setToDate(updatedDate);
      setDate((prev) => (prev ? { ...prev, to: updatedDate } : undefined));
    }
  };

  const handleQuickTimeOption = (hours: number, minutes: number) => {
    const now = new Date();
    const endTime = new Date(now);
    const startTime = new Date(now.getTime() - (hours * 60 + minutes) * 60 * 1000);

    setFromDate(startTime);
    setToDate(endTime);
    setDate({ from: startTime, to: endTime });

    // Update time states
    setFromHour(startTime.getHours());
    setFromMinute(startTime.getMinutes());
    setToHour(endTime.getHours());
    setToMinute(endTime.getMinutes());

    // Close the popover
    setCalendarOpen(false);
  };

  return (
    <div className="flex items-center space-x-2">
      <DropdownMenu onOpenChange={setDropdownOpen}>
        <DropdownMenuTrigger asChild>
          <Button
            variant="outline"
            className="w-full rounded-md flex items-center justify-between px-3 pr-2 h-8"
          >
            <BodySmall>
              {dateRange === DateRangeValue.NONE || dateRange == null
                ? 'Select date range'
                : dateRange === DateRangeValue.CUSTOM
                  ? 'Custom range'
                  : `Last ${dateRange.replace('last', '').replace(/(\d+)/, '$1 ')}`}
            </BodySmall>
            <ChevronDown
              className={`h-4 w-4 shrink-0 transition-transform duration-200 ${dropdownOpen ? 'rotate-180' : ''}`}
            />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent className="w-56 rounded-md" align="end" sideOffset={6} alignOffset={0}>
          {showSearch && !isLoading && (
            <div className="border-b">
              <div className="flex items-center px-2 py-0">
                <Search className="h-4 w-4 mr-2 text-muted-foreground" />
                <Input
                  placeholder="Search..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  onClick={(e) => e.stopPropagation()}
                  onKeyDown={(e) => e.stopPropagation()}
                  className="h-8 border-0 focus-visible:ring-0 focus-visible:ring-offset-0 p-0"
                />
              </div>
            </div>
          )}
          <div className="max-h-[300px] overflow-y-auto">
            {showSearch && <div className="px-2 py-1 text-sm text-secondary">Date ranges</div>}
            {isLoading ? (
              <DropdownSkeleton />
            ) : (
              <DropdownMenuRadioGroup
                value={dateRange}
                onValueChange={(value) => handleSelectChange(value as DateRangeValue)}
              >
                {filteredRanges.map((range, index) => (
                  <DropdownMenuRadioItem
                    key={range}
                    value={range}
                    className={`flex items-center gap-2 pl-8 overflow-hidden`}
                  >
                    {range === DateRangeValue.NONE
                      ? 'None'
                      : range === DateRangeValue.CUSTOM
                        ? 'Custom range'
                        : `Last ${range.replace('last', '').replace(/(\d+)/, '$1 ')}`}
                  </DropdownMenuRadioItem>
                ))}
              </DropdownMenuRadioGroup>
            )}
          </div>
        </DropdownMenuContent>
      </DropdownMenu>
      {dateRange === DateRangeValue.CUSTOM && (
        <Popover onOpenChange={setCalendarOpen}>
          <PopoverTrigger asChild>
            <Button
              variant={'outline'}
              className={cn(
                'w-full justify-between text-left font-normal rounded-md px-3 pr-2 h-8',
                !date && 'text-muted-foreground',
              )}
            >
              <div className="flex items-center">
                <CalendarIcon className="mr-2 h-4 w-4" />
                {date?.from ? (
                  date.to ? (
                    <>
                      {format(date.from, 'LLL dd, y HH:mm')} - {format(date.to, 'LLL dd, y HH:mm')}
                    </>
                  ) : (
                    format(date.from, 'LLL dd, y HH:mm')
                  )
                ) : (
                  <BodySmall>Pick a date range</BodySmall>
                )}
              </div>
              <ChevronDown
                className={`h-4 w-4 shrink-0 transition-transform duration-200 ${calendarOpen ? 'rotate-180' : ''}`}
              />
            </Button>
          </PopoverTrigger>
          <PopoverContent
            className="w-auto rounded-md bg-background-secondary"
            align="end"
            sideOffset={6}
            alignOffset={0}
          >
            <div className="flex space-x-4 p-4">
              {/* Quick time options panel */}
              <div className="border-r pr-4 space-y-2 w-32 flex-shrink-0">
                <div className="text-sm font-medium">Quick Options</div>
                {QUICK_TIME_OPTIONS.map((option) => (
                  <Button
                    key={option.label}
                    variant="ghost"
                    size="sm"
                    className="p-0 w-full justify-start text-xs h-6"
                    onClick={() => handleQuickTimeOption(option.hours, option.minutes)}
                  >
                    {option.label}
                  </Button>
                ))}
              </div>

              {/* Calendar and time picker */}
              <div className="flex space-x-4">
                <Calendar
                  initialFocus
                  mode="range"
                  defaultMonth={date?.from}
                  selected={date}
                  onSelect={(newDate) => {
                    setDate(newDate);
                    if (newDate?.from) {
                      const updatedFromDate = updateDateWithTime(
                        newDate.from,
                        fromHour,
                        fromMinute,
                      );
                      setFromDate(updatedFromDate);
                    }
                    if (newDate?.to) {
                      const updatedToDate = updateDateWithTime(newDate.to, toHour, toMinute);
                      setToDate(updatedToDate);
                    }
                  }}
                  numberOfMonths={1}
                />

                {/* Time picker section */}
                <div className="border-l pl-2 space-y-4">
                  <div>
                    <div className="text-sm font-medium mb-2 pl-2">From time</div>
                    <TimePicker
                      selectedHour={fromHour}
                      selectedMinute={fromMinute}
                      onHourChange={(hour) => handleFromTimeChange(hour, fromMinute)}
                      onMinuteChange={(minute) => handleFromTimeChange(fromHour, minute)}
                    />
                  </div>

                  <div>
                    <div className="text-sm font-medium mb-2 pl-2">To time</div>
                    <TimePicker
                      selectedHour={toHour}
                      selectedMinute={toMinute}
                      onHourChange={(hour) => handleToTimeChange(hour, toMinute)}
                      onMinuteChange={(minute) => handleToTimeChange(toHour, minute)}
                    />
                  </div>
                </div>
              </div>
            </div>
          </PopoverContent>
        </Popover>
      )}
    </div>
  );
};
