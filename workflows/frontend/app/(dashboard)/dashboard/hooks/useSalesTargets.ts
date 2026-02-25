import { useMemo, useState, useEffect } from 'react';
import salesTargetsData from '../sales_targets.json';
import { DashboardData } from '@/app/utils/charts';

/**
 * Generates epoch milliseconds for today and the past 6 days
 * Returns array of 7 timestamps: [today, yesterday, 2 days ago, ..., 6 days ago]
 * Each timestamp is set to start of day (00:00:00)
 */
const getLast7DaysTimestamps = (): number[] => {
  const today = new Date();
  today.setHours(0, 0, 0, 0);

  const timestamps: number[] = [];
  for (let i = 0; i < 7; i++) {
    const date = new Date(today);
    date.setDate(date.getDate() - i);
    timestamps.push(date.getTime());
  }

  return timestamps;
};

/**
 * Hook to process sales targets data with dynamic timestamps
 * Replaces label timestamps in column and line charts with dates from the last 7 days
 */
export const useSalesTargets = (salesMode: boolean, dashboardData: DashboardData | undefined) => {
  // Track current date to ensure timestamps update daily
  const [currentDateKey, setCurrentDateKey] = useState(() => {
    const today = new Date();
    return `${today.getFullYear()}-${today.getMonth()}-${today.getDate()}`;
  });

  // Update date key when the day changes
  useEffect(() => {
    const checkDateChange = () => {
      const today = new Date();
      const newDateKey = `${today.getFullYear()}-${today.getMonth()}-${today.getDate()}`;
      if (newDateKey !== currentDateKey) {
        setCurrentDateKey(newDateKey);
      }
    };

    checkDateChange();
    const interval = setInterval(checkDateChange, 60000);
    return () => clearInterval(interval);
  }, [currentDateKey]);

  // Process sales targets data when sales mode is enabled
  const data = useMemo(() => {
    if (salesMode && salesTargetsData) {
      // Replace label timestamps in column and line charts with dynamic dates
      const timestamps = getLast7DaysTimestamps();
      const processed: DashboardData = JSON.parse(JSON.stringify(salesTargetsData));

      processed.charts = processed.charts.map((chart) => {
        if ((chart.type === 'column' || chart.type === 'line') && chart.data?.chart_data) {
          chart.data.chart_data.forEach((series) => {
            if (series.data && Array.isArray(series.data)) {
              series.data.forEach((point, index) => {
                // Data points are oldest to newest, so reverse the mapping
                // index 0 (oldest) -> timestamps[6] (6 days ago)
                // index 6 (newest) -> timestamps[0] (today)
                const timestampIndex = timestamps.length - 1 - index;
                if (timestampIndex >= 0 && timestampIndex < timestamps.length && point.label) {
                  point.label = timestamps[timestampIndex];
                }
              });
            }
          });
        }
        return chart;
      });

      return processed;
    }
    return dashboardData;
  }, [salesMode, dashboardData, currentDateKey]);

  return data;
};
