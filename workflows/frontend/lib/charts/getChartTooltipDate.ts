import { formatInTimeZone } from 'date-fns-tz';
import { DateRangeValue } from '@/components/ui/date-range-picker';

interface GetChartTooltipDateArgsIface {
  timestamp: number | string;
  timezone: string;
  timeRange?: DateRangeValue;
  timeRangeStart?: number;
  timeRangeEnd?: number;
}

export const getChartTooltipDate = (args: GetChartTooltipDateArgsIface) => {
  const { timestamp, timezone, timeRange, timeRangeStart, timeRangeEnd } = args;
  try {
    if (!timestamp || isNaN(Number(timestamp))) {
      return String(timestamp);
    }

    const timestampAsInt = typeof timestamp === 'string' ? parseInt(timestamp) : timestamp;

    // Determine format based on time difference (matching backend logic)
    let format: string;

    if (timeRangeStart && timeRangeEnd) {
      const timeDiffInMs = timeRangeEnd - timeRangeStart;
      const ONE_HOUR_MS = 60 * 60 * 1000;

      // Last 1 Day
      if (timeDiffInMs <= ONE_HOUR_MS * 25) {
        format = 'h:mm aa';
      }
      // Over 1 day
      else {
        format = 'MMM do'; // Show date for monthly intervals
      }
    } else {
      // Fallback to original logic for predefined ranges
      switch (timeRange) {
        case 'custom':
        case 'last1month':
        case 'last1week':
          format = 'MMM do';
          break;
        case 'last1hour':
        case 'last6hours':
        case 'last1day':
        default:
          format = 'h:mm aa';
          break;
      }
    }

    return formatInTimeZone(timestampAsInt, timezone, format);
  } catch (e) {
    return String(timestamp);
  }
};
