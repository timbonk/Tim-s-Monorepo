import { TimeRange } from '@/app/(dashboard)/dashboard/types';

export const updateTimeRangeEndDateToNow = (timeRange: TimeRange): TimeRange => {
  if (timeRange.lookback?.startsWith('last')) {
    const updatedTimeRange = {
      start_time: timeRange.start_time,
      end_time: Date.now(),
      timezone: timeRange.timezone,
    };

    return updatedTimeRange;
  }
  return timeRange;
};
