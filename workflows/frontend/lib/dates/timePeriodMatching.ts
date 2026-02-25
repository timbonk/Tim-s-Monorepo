import { DateRangeValue } from '@/components/ui/date-range-picker';
import dayjs from 'dayjs';
import quarterOfYear from 'dayjs/plugin/quarterOfYear';

dayjs.extend(quarterOfYear);

export const PERIOD_MATCH_TOLERANCE_MS = 60 * 1000;

export type XtdBoundaryPeriod = 'mtd' | 'qtd' | 'ytd';
export type InferredTimePeriod = 'all_time' | 'today' | '7d' | '4w' | XtdBoundaryPeriod | 'custom';

export interface InferTimePeriodInput {
  start_time: number;
  end_time: number;
  lookback?: DateRangeValue;
  xtd_period?: XtdBoundaryPeriod;
}

export function isWithinTolerance(actual: number, expected: number) {
  return Math.abs(actual - expected) <= PERIOD_MATCH_TOLERANCE_MS;
}

export function matchXtdBoundary(
  startTime: number,
  endTime: number,
): XtdBoundaryPeriod | undefined {
  const end = dayjs(endTime);
  if (!end.isValid()) {
    return undefined;
  }

  if (isWithinTolerance(startTime, end.startOf('month').valueOf())) {
    return 'mtd';
  }

  if (isWithinTolerance(startTime, end.startOf('quarter').valueOf())) {
    return 'qtd';
  }

  if (isWithinTolerance(startTime, end.startOf('year').valueOf())) {
    return 'ytd';
  }

  return undefined;
}

export function isXtdBoundaryTimeRange(startTime: number, endTime: number) {
  return matchXtdBoundary(startTime, endTime) !== undefined;
}

function matchDurationPeriod(
  startTime: number,
  endTime: number,
): 'today' | '7d' | '4w' | undefined {
  const end = dayjs(endTime);
  if (!end.isValid()) {
    return undefined;
  }

  if (isWithinTolerance(startTime, end.subtract(1, 'day').valueOf())) {
    return 'today';
  }

  if (isWithinTolerance(startTime, end.subtract(7, 'day').valueOf())) {
    return '7d';
  }

  if (isWithinTolerance(startTime, end.subtract(4, 'week').valueOf())) {
    return '4w';
  }

  return undefined;
}

export function inferSelectedPeriod(
  timeRange: InferTimePeriodInput,
): InferredTimePeriod | undefined {
  if (timeRange.start_time <= 0) {
    return 'all_time';
  }

  const end = dayjs(timeRange.end_time);
  if (!end.isValid()) {
    return undefined;
  }

  // Use lookback as a tiebreaker when boundary times overlap (e.g. 7d vs mtd).
  if (timeRange.lookback === DateRangeValue.LAST_1_DAY) {
    return matchDurationPeriod(timeRange.start_time, timeRange.end_time) === 'today'
      ? 'today'
      : undefined;
  }

  if (timeRange.lookback === DateRangeValue.LAST_1_WEEK) {
    return matchDurationPeriod(timeRange.start_time, timeRange.end_time) === '7d'
      ? '7d'
      : undefined;
  }

  if (timeRange.lookback === DateRangeValue.LAST_1_MONTH) {
    return matchDurationPeriod(timeRange.start_time, timeRange.end_time) === '4w'
      ? '4w'
      : undefined;
  }

  // Prefer the explicitly persisted XTD choice when boundaries overlap
  // (e.g. in Q1, startOf('quarter') === startOf('year')).
  if (timeRange.xtd_period && isXtdBoundaryTimeRange(timeRange.start_time, timeRange.end_time)) {
    return timeRange.xtd_period;
  }

  const xtdPeriod = matchXtdBoundary(timeRange.start_time, timeRange.end_time);
  if (xtdPeriod) {
    return xtdPeriod;
  }

  const durationPeriod = matchDurationPeriod(timeRange.start_time, timeRange.end_time);
  if (durationPeriod) {
    return durationPeriod;
  }

  if (timeRange.lookback === DateRangeValue.CUSTOM) {
    return 'custom';
  }

  return undefined;
}
