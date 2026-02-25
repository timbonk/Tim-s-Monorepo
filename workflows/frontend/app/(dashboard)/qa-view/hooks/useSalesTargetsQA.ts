import { useMemo, useState, useEffect } from 'react';
import salesTargetsAQAData from '../sales_targets_aqa_charts.json';
import salesTargetsAQAMetrics from '../sales_targets_aqa_metrics.json';
import { DashboardData } from '@/app/utils/charts';
import { QAMetricsResponse } from '../types';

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
 * Hook to process sales targets charts data with dynamic timestamps
 * Replaces label timestamps in line charts with dates from the last 7 days
 */
export const useSalesTargetsQACharts = (
  salesMode: boolean,
  chartsData: DashboardData | undefined,
) => {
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
    if (salesMode && salesTargetsAQAData) {
      // Replace label timestamps in line charts with dynamic dates
      const timestamps = getLast7DaysTimestamps();
      const processed: DashboardData = JSON.parse(JSON.stringify(salesTargetsAQAData));

      processed.charts = processed.charts.map((chart) => {
        if (chart.type === 'line' && chart.data?.chart_data) {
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
    return chartsData;
  }, [salesMode, chartsData, currentDateKey]);

  return data;
};

/**
 * Hook to get sales targets metrics data
 */
export const useSalesTargetsQAMetrics = (
  salesMode: boolean,
  metricsData: QAMetricsResponse | undefined,
) => {
  return useMemo(() => {
    if (salesMode && salesTargetsAQAMetrics) {
      // Convert the JSON structure to QAMetricsResponse format
      const processed = JSON.parse(JSON.stringify(salesTargetsAQAMetrics));
      return {
        metrics: processed,
        total_tickets: 350000, // Default total, could be calculated if needed
      } as QAMetricsResponse;
    }
    return metricsData;
  }, [salesMode, metricsData]);
};
