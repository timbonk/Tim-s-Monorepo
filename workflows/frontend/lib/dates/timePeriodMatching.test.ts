import { describe, expect, it } from 'vitest';
import { DateRangeValue } from '@/components/ui/date-range-picker';
import dayjs from 'dayjs';
import {
  PERIOD_MATCH_TOLERANCE_MS,
  inferSelectedPeriod,
  isXtdBoundaryTimeRange,
  matchXtdBoundary,
} from './timePeriodMatching';

describe('inferSelectedPeriod', () => {
  it('prefers 7d when lookback is last1week near an mtd boundary', () => {
    const end = dayjs().year(2026).month(2).date(8).hour(0).minute(0).second(30).millisecond(0);
    const start = end.subtract(7, 'day');

    expect(
      inferSelectedPeriod({
        start_time: start.valueOf(),
        end_time: end.valueOf(),
        lookback: DateRangeValue.LAST_1_WEEK,
      }),
    ).toBe('7d');
  });

  it('prefers mtd for custom lookback on the same boundary window', () => {
    const end = dayjs().year(2026).month(2).date(8).hour(0).minute(0).second(30).millisecond(0);
    const start = end.startOf('month');

    expect(
      inferSelectedPeriod({
        start_time: start.valueOf(),
        end_time: end.valueOf(),
        lookback: DateRangeValue.CUSTOM,
      }),
    ).toBe('mtd');
  });

  it('prefers today when lookback is last1day near an mtd boundary', () => {
    const end = dayjs().year(2026).month(2).date(2).hour(0).minute(0).second(30).millisecond(0);
    const start = end.subtract(1, 'day');

    expect(
      inferSelectedPeriod({
        start_time: start.valueOf(),
        end_time: end.valueOf(),
        lookback: DateRangeValue.LAST_1_DAY,
      }),
    ).toBe('today');
  });

  it('prefers 4w when lookback is last1month even on a month boundary', () => {
    // On the 29th at ~midnight, 4 weeks back lands on the 1st (month start),
    // so both matchXtdBoundary and matchDurationPeriod match.
    const end = dayjs().year(2026).month(2).date(29).hour(0).minute(0).second(30).millisecond(0);
    const start = end.subtract(4, 'week');

    expect(matchXtdBoundary(start.valueOf(), end.valueOf())).toBe('mtd');

    expect(
      inferSelectedPeriod({
        start_time: start.valueOf(),
        end_time: end.valueOf(),
        lookback: DateRangeValue.LAST_1_MONTH,
      }),
    ).toBe('4w');
  });

  it('prefers explicit xtd_period when boundaries overlap (Q1: ytd vs qtd)', () => {
    const end = dayjs().year(2026).month(1).date(15).hour(14).minute(0).second(0).millisecond(0);
    const start = end.startOf('year');

    expect(
      inferSelectedPeriod({
        start_time: start.valueOf(),
        end_time: end.valueOf(),
        lookback: DateRangeValue.CUSTOM,
        xtd_period: 'ytd',
      }),
    ).toBe('ytd');

    expect(
      inferSelectedPeriod({
        start_time: start.valueOf(),
        end_time: end.valueOf(),
        lookback: DateRangeValue.CUSTOM,
        xtd_period: 'qtd',
      }),
    ).toBe('qtd');
  });

  it('prefers explicit xtd_period when month start equals quarter start', () => {
    const end = dayjs().year(2026).month(3).date(15).hour(10).minute(0).second(0).millisecond(0);
    const start = end.startOf('quarter');

    expect(
      inferSelectedPeriod({
        start_time: start.valueOf(),
        end_time: end.valueOf(),
        lookback: DateRangeValue.CUSTOM,
        xtd_period: 'qtd',
      }),
    ).toBe('qtd');
  });

  it('returns custom when custom range does not match presets', () => {
    expect(
      inferSelectedPeriod({
        start_time: dayjs()
          .year(2026)
          .month(2)
          .date(3)
          .hour(10)
          .minute(12)
          .second(0)
          .millisecond(0)
          .valueOf(),
        end_time: dayjs()
          .year(2026)
          .month(2)
          .date(8)
          .hour(13)
          .minute(45)
          .second(0)
          .millisecond(0)
          .valueOf(),
        lookback: DateRangeValue.CUSTOM,
      }),
    ).toBe('custom');
  });
});

describe('isXtdBoundaryTimeRange', () => {
  it('matches real XTD boundaries', () => {
    const end = dayjs().year(2026).month(2).date(1).hour(12).minute(0).second(0).millisecond(0);
    const start = end.startOf('month');

    expect(matchXtdBoundary(start.valueOf(), end.valueOf())).toBe('mtd');
    expect(isXtdBoundaryTimeRange(start.valueOf(), end.valueOf())).toBe(true);
  });

  it('respects tolerance limits', () => {
    const end = dayjs().year(2026).month(2).date(8).hour(0).minute(0).second(0).millisecond(0);
    const monthStart = end.startOf('month').valueOf();

    expect(isXtdBoundaryTimeRange(monthStart + PERIOD_MATCH_TOLERANCE_MS, end.valueOf())).toBe(
      true,
    );
    expect(isXtdBoundaryTimeRange(monthStart + PERIOD_MATCH_TOLERANCE_MS + 1, end.valueOf())).toBe(
      false,
    );
  });
});
