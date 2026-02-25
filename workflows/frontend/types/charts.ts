export interface HistogramEntry {
  timestamp: number;
  total: number;
  breakdown: Array<{
    breakdown_item: string;
    count: number;
    percentage: number;
  }>;
}
