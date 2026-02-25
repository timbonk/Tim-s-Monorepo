import { format } from 'date-fns';

interface ChartDataPoint {
  name: string;
  [key: string]: string | number;
}

export const transformChartDates = (inputData: ChartDataPoint[]) => {
  // Check if all dates are the same
  const dates = inputData.map((item) => {
    const date = new Date(Number(item.name));
    return format(date, 'yyyy-MM-dd');
  });
  const uniqueDates = new Set(dates);
  const allSameDate = uniqueDates.size === 1;

  // Check if all dates are unique (no day appears twice)
  const dateCount: { [key: string]: number } = {};
  dates.forEach((dateStr) => {
    dateCount[dateStr] = (dateCount[dateStr] || 0) + 1;
  });
  const allDatesUnique = Object.values(dateCount).every((count) => count === 1);

  // Map to track used labels to ensure uniqueness
  const usedLabels = new Set();

  // Process each data point
  const result = inputData.map((item) => {
    const { name, ...rest } = item;
    const date = new Date(Number(name));
    let formattedDate = null;

    // Determine basic format based on our date analysis
    if (allSameDate) {
      // Same day - show only time with rounding
      for (const minuteInterval of [15, 5, 1]) {
        if (formattedDate !== null) continue;

        const minutes = date.getMinutes();
        const roundedMinutes = Math.round(minutes / minuteInterval) * minuteInterval;

        const roundedDate = new Date(date);
        roundedDate.setMinutes(roundedMinutes % 60);
        if (roundedMinutes === 60) {
          roundedDate.setHours(roundedDate.getHours() + 1);
        }

        const candidate = format(roundedDate, 'hh:mm a');
        if (!usedLabels.has(candidate)) {
          formattedDate = candidate;
          usedLabels.add(candidate);
        }
      }
    } else if (allDatesUnique) {
      // All unique dates - show only date, no time
      formattedDate = format(date, 'MM/dd/yy');
      // No need to check for duplicates since we've verified all dates are unique
      usedLabels.add(formattedDate);
    } else {
      // Mixed dates with some duplicates - show date and time with rounding
      for (const minuteInterval of [15, 5, 1]) {
        if (formattedDate !== null) continue;

        const minutes = date.getMinutes();
        const roundedMinutes = Math.round(minutes / minuteInterval) * minuteInterval;

        const roundedDate = new Date(date);
        roundedDate.setMinutes(roundedMinutes % 60);
        if (roundedMinutes === 60) {
          roundedDate.setHours(roundedDate.getHours() + 1);
        }

        const candidate = `${format(date, 'MMM d')}\n${format(roundedDate, 'hh:mm a')}`;
        if (!usedLabels.has(candidate)) {
          formattedDate = candidate;
          usedLabels.add(candidate);
        }
      }
    }

    // If we couldn't find a unique label, skip this data point
    if (formattedDate === null) {
      return null;
    }

    return {
      name: formattedDate,
      ...Object.entries(rest).reduce(
        (acc, [key, value]) => ({
          ...acc,
          [key]: typeof value === 'number' ? value : 0,
        }),
        {},
      ),
    };
  });

  // Filter out null values (skipped data points)
  return result.filter((item) => item !== null);
};
