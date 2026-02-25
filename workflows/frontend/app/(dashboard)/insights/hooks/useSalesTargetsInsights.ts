import { useMemo } from 'react';
import salesTargetsInsightsJson from '../sales_targets_insights.json';
import salesTargetsInsightsListJson from '../sales_targets_insights_list.json';
import { GetInsightsResponse, OrgInsightItem } from '../types';

// Cast demo JSON at import boundary - TypeScript widens JSON strings
const salesTargetsInsightsData = salesTargetsInsightsJson as GetInsightsResponse;
const salesTargetsInsightsListData = salesTargetsInsightsListJson as OrgInsightItem[];

/**
 * Hook to process sales targets insights data when sales mode is enabled
 */
export const useSalesTargetsInsights = (
  salesMode: boolean,
  insightsData: GetInsightsResponse | undefined,
) => {
  // Process sales targets insights data when sales mode is enabled
  const data = useMemo(() => {
    if (salesMode && salesTargetsInsightsData) {
      const salesData = salesTargetsInsightsData;

      // Update created_at to be 2 hours ago from now for all runs
      const now = new Date();
      const twoHoursAgo = new Date(now.getTime() - 1.8 * 60 * 60 * 1000);
      const twoHoursAgoISO = twoHoursAgo.toISOString();

      const updatedRuns =
        salesData.runs?.map((run) => ({
          ...run,
          created_at: twoHoursAgoISO,
        })) || [];

      // The sales data needs selectedRun to be set for the page to render
      const selectedRun = salesData.selectedRun || (updatedRuns.length > 0 ? updatedRuns[0] : null);
      const processedSelectedRun = selectedRun
        ? {
            ...selectedRun,
            created_at: twoHoursAgoISO,
          }
        : undefined;

      return {
        ...salesData,
        runs: updatedRuns,
        selectedRun: processedSelectedRun,
      };
    }
    return insightsData;
  }, [salesMode, insightsData]);

  // Also return org insights list when in sales mode
  const orgInsights = useMemo(() => {
    if (salesMode && salesTargetsInsightsListData) {
      return salesTargetsInsightsListData;
    }
    return undefined;
  }, [salesMode]);

  return { data, orgInsights };
};
