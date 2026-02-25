import { useState, useCallback, useMemo } from 'react';
import { useAtom } from 'jotai';
import { ticketsTicketFilterAtom } from '@/jotai/tickets';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { DateRangeValue } from '@/components/ui/date-range-picker';
import { useTimezone } from '@/hooks/use-timezone';
import { inferSelectedPeriod, type InferredTimePeriod } from '@/lib/dates/timePeriodMatching';
import dayjs from 'dayjs';
import quarterOfYear from 'dayjs/plugin/quarterOfYear';
import type { XtdPeriod } from '../xtd-dropdown';
import type { TimePeriodOption } from '../time-period-selector';

dayjs.extend(quarterOfYear);

export type TimePeriodValue = InferredTimePeriod;

export const DEFAULT_TIME_PERIODS: TimePeriodOption[] = [
  { label: 'All time', value: 'all_time' },
  { label: 'Today', value: 'today' },
  { label: '7D', value: '7d' },
  { label: '4W', value: '4w' },
  { label: 'XTD', value: 'xtd', hasChevron: true },
];

function computeTimeRange(period: TimePeriodValue, customStart?: Date, customEnd?: Date) {
  const now = dayjs();
  switch (period) {
    case 'all_time':
      return { start_time: 0, end_time: now.valueOf() };
    case 'today':
      return { start_time: now.subtract(1, 'day').valueOf(), end_time: now.valueOf() };
    case '7d':
      return { start_time: now.subtract(7, 'day').valueOf(), end_time: now.valueOf() };
    case '4w':
      return { start_time: now.subtract(4, 'week').valueOf(), end_time: now.valueOf() };
    case 'mtd':
      return { start_time: now.startOf('month').valueOf(), end_time: now.valueOf() };
    case 'qtd':
      return { start_time: now.startOf('quarter').valueOf(), end_time: now.valueOf() };
    case 'ytd':
      return { start_time: now.startOf('year').valueOf(), end_time: now.valueOf() };
    case 'custom':
      return {
        start_time: customStart?.getTime() ?? now.subtract(1, 'week').valueOf(),
        end_time: customEnd?.getTime() ?? now.valueOf(),
      };
  }
}

function getLookbackForPeriod(period: TimePeriodValue): DateRangeValue {
  switch (period) {
    case 'today':
      return DateRangeValue.LAST_1_DAY;
    case '7d':
      return DateRangeValue.LAST_1_WEEK;
    case '4w':
      return DateRangeValue.LAST_1_MONTH;
    case 'all_time':
    case 'mtd':
    case 'qtd':
    case 'ytd':
    case 'custom':
      return DateRangeValue.CUSTOM;
  }
}

export function useTimePeriod() {
  const [, setTicketFilter] = useAtom(ticketsTicketFilterAtom);
  const [globalTicketFilter, setGlobalTicketFilter] = useAtom(globalTicketFilterAtom);
  const globalTimeRange = globalTicketFilter.time_range;
  const timezone = useTimezone();

  const [xtdOpen, setXtdOpen] = useState(false);

  const selectedPeriod = useMemo(
    () => inferSelectedPeriod(globalTimeRange),
    [
      globalTimeRange.start_time,
      globalTimeRange.end_time,
      globalTimeRange.lookback,
      globalTimeRange.xtd_period,
    ],
  );

  const customStartDate = useMemo(
    () => (selectedPeriod === 'custom' ? new Date(globalTimeRange.start_time) : null),
    [selectedPeriod, globalTimeRange.start_time],
  );

  const customEndDate = useMemo(
    () => (selectedPeriod === 'custom' ? new Date(globalTimeRange.end_time) : null),
    [selectedPeriod, globalTimeRange.end_time],
  );

  const applyTimeRange = useCallback(
    (period: TimePeriodValue, customStart?: Date, customEnd?: Date) => {
      const { start_time, end_time } = computeTimeRange(period, customStart, customEnd);
      const xtdPeriod =
        period === 'mtd' || period === 'qtd' || period === 'ytd' ? period : undefined;
      const newTimeRange = {
        start_time,
        end_time,
        lookback: getLookbackForPeriod(period),
        timezone,
        xtd_period: xtdPeriod,
      };

      setGlobalTicketFilter((prev) => ({
        ...prev,
        time_range: newTimeRange,
      }));

      setTicketFilter((prev) => ({
        ...prev,
        time_range: newTimeRange,
        page: 1,
      }));
    },
    [setTicketFilter, setGlobalTicketFilter, timezone],
  );

  const handlePeriodSelect = useCallback(
    (value: string) => {
      const period = value as TimePeriodValue;
      applyTimeRange(period);
    },
    [applyTimeRange],
  );

  const handleXtdPeriodSelect = useCallback(
    (period: XtdPeriod) => {
      applyTimeRange(period);
    },
    [applyTimeRange],
  );

  const handleCustomApply = useCallback(
    (startDate: Date, endDate: Date) => {
      applyTimeRange('custom', startDate, endDate);
    },
    [applyTimeRange],
  );

  const handleXtdClose = useCallback(() => setXtdOpen(false), []);

  return {
    selectedPeriod: selectedPeriod ?? '',
    xtdOpen,
    setXtdOpen,
    customStartDate,
    customEndDate,
    timezone,
    handlePeriodSelect,
    handleXtdPeriodSelect,
    handleCustomApply,
    handleXtdClose,
  };
}
