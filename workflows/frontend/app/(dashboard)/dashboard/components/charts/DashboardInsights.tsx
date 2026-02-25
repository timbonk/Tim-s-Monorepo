import React from 'react';
import { InsightsChartData } from '@/app/utils/charts/types';
import { useRouter } from 'next/navigation';
import { useAtomValue, useSetAtom } from 'jotai';
import {
  WaterfallChartRecharts as WaterfallChart,
  ChartInsightItem,
} from '@/components/charts/charts/WaterfallChartRecharts';
import { InsightImprovementDirection } from '@/app/(dashboard)/insights/types';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import {
  getOrgInsights,
  getInsightRuns,
  getDashboardInsightPreview,
} from '@/app/(dashboard)/insights/actions';
import type { OrgInsightItem, TicketMedium } from '@/app/(dashboard)/insights/types';
import { SortBy, SortOrder, TimePeriod } from '@/app/(dashboard)/insights/types';
import { NoResults } from '@/components/charts/components/NoResults';
import { atomWithStorage, createJSONStorage } from 'jotai/utils';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';

interface DashboardInsightsProps {
  chart: InsightsChartData;
  isIntentsDrilldown?: boolean;
}

export const DashboardInsights = ({
  chart,
  isIntentsDrilldown = false,
}: DashboardInsightsProps) => {
  const router = useRouter();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const globalFilter = useAtomValue(globalTicketFilterAtom);
  const previewCacheAtom = React.useMemo(
    () =>
      atomWithStorage<Record<string, any>>(
        'insightPreviewCache',
        {},
        createJSONStorage(() => sessionStorage),
      ),
    [],
  );
  const previewCache = useAtomValue(previewCacheAtom);
  const setPreviewCache = useSetAtom(previewCacheAtom);

  // Local insight selector state ("latest" uses backend-provided chart data)
  const [insights, setInsights] = React.useState<OrgInsightItem[]>([]);
  const [selectedInsightId, setSelectedInsightId] = React.useState<string>('');
  const [isLoadingDynamic, setIsLoadingDynamic] = React.useState<boolean>(false);
  const [dynamicItems, setDynamicItems] = React.useState<any[] | null>(null);
  const [dynamicTicketStats, setDynamicTicketStats] = React.useState<any | null>(null);
  const [initialized, setInitialized] = React.useState<boolean>(false);
  // Track the currently selected run_id to use for preview calls
  const [selectedRunId, setSelectedRunId] = React.useState<string>('');

  // Fetch list of insights for this org/medium
  React.useEffect(() => {
    let isMounted = true;
    (async () => {
      try {
        if (!accessToken) return;
        const medium = globalFilter.ticket_medium as TicketMedium;
        const list = await getOrgInsights(accessToken, undefined, medium);
        if (isMounted) setInsights(list || []);
      } catch (e) {
        // no-op
      }
    })();
    return () => {
      isMounted = false;
    };
  }, [accessToken, globalFilter?.ticket_medium]);

  // On mount, pick the insight with the latest run across the org and preselect it
  React.useEffect(() => {
    let isMounted = true;
    (async () => {
      try {
        if (!accessToken || initialized) return;
        setIsLoadingDynamic(true);
        const data = await getInsightRuns(accessToken, undefined, {
          ticket_medium: globalFilter.ticket_medium as TicketMedium,
          sort_by: SortBy.CREATED_AT,
          sort_order: SortOrder.DESC,
          page: 1,
          items_per_page: 10,
          time_period: TimePeriod.TODAY,
          tz_str: 'UTC',
        } as any);
        const run = (data as any)?.selectedRun || (data as any)?.runs?.[0] || null;
        if (isMounted && run) {
          setSelectedInsightId(run.insight);
          setSelectedRunId(run.id);
          if (!isIntentsDrilldown) {
            setDynamicItems(run.items || []);
            setDynamicTicketStats(run.ticket_statistics || null);
          }
        } else if (isMounted) {
          // No runs available; clear dynamic data so UI shows empty/skeleton accordingly
          setSelectedRunId('');
          setDynamicItems([]);
          setDynamicTicketStats(null);
        }
      } catch (e) {
        // no-op fallback to chart data
      } finally {
        if (isMounted) {
          setInitialized(true);
          setIsLoadingDynamic(false);
        }
      }
    })();
    return () => {
      isMounted = false;
    };
  }, [accessToken, globalFilter?.ticket_medium, initialized]);

  // Fetch insight data for a specific insight using the non-dynamic get_insight_runs path
  React.useEffect(() => {
    let isMounted = true;
    const fetchDynamic = async () => {
      if (!accessToken) return;
      if (!selectedInsightId) {
        if (isMounted) {
          setDynamicItems(null);
          setDynamicTicketStats(null);
        }
        return;
      }
      try {
        setIsLoadingDynamic(true);
        const data = await getInsightRuns(accessToken, undefined, {
          ticket_medium: globalFilter.ticket_medium as TicketMedium,
          sort_by: SortBy.CREATED_AT,
          sort_order: SortOrder.DESC,
          page: 1,
          items_per_page: 10,
          time_period: TimePeriod.TODAY,
          tz_str: 'UTC',
          insight_id: selectedInsightId,
        } as any);
        const run = (data as any)?.selectedRun || (data as any)?.runs?.[0] || null;
        if (isMounted) {
          setSelectedRunId(run?.id || '');
          if (!isIntentsDrilldown) {
            setDynamicItems(run?.items || []);
            setDynamicTicketStats(run?.ticket_statistics || null);
          }
        }
      } catch (e) {
        if (isMounted) {
          setDynamicItems(null);
          setDynamicTicketStats(null);
        }
      } finally {
        if (isMounted) setIsLoadingDynamic(false);
      }
    };
    fetchDynamic();
    return () => {
      isMounted = false;
    };
  }, [selectedInsightId, accessToken, globalFilter?.ticket_medium]);

  // Drilldown-only: call preview endpoint whenever filters or run_id change
  React.useEffect(() => {
    if (!isIntentsDrilldown) return;
    let abort = false;
    let timeout: any;

    const run = async () => {
      if (!accessToken || !selectedRunId) return;
      try {
        // Debounce 300ms to avoid thrashing on quick crumb changes
        await new Promise((r) => (timeout = setTimeout(r, 300)));
        if (abort) return;

        const params = {
          run_id: selectedRunId,
          intent: globalFilter.intents?.[0],
          sub_intents: globalFilter.sub_intents,
        } as any;
        const key = `${selectedRunId}|${params.intent || ''}|${(params.sub_intents || []).join(',')}`;
        const cached = previewCache?.[key];
        if (cached) {
          // Serve from cache and skip network call entirely
          setDynamicItems(cached.items || []);
          setDynamicTicketStats(cached.ticket_statistics || null);
          setIsLoadingDynamic(false);
          return;
        } else {
          // No cache: show skeleton while fetching
          setIsLoadingDynamic(true);
          setDynamicItems(null);
          setDynamicTicketStats(null);
        }
        const preview = await getDashboardInsightPreview(accessToken, params);
        if (abort) return;

        // For now, preview returns base items/stats and an is_filtered flag
        const items = Array.isArray(preview?.items) ? preview.items : null;
        const stats = preview?.insight_run?.ticket_statistics || null;
        setDynamicItems(items);
        setDynamicTicketStats(stats);
        setPreviewCache((prev) => ({
          ...prev,
          [key]: { items, ticket_statistics: stats, ts: Date.now() },
        }));
      } catch (e) {
        if (!abort) {
          // For drilldown preview, do not fallback; show empty state
          setDynamicItems([]);
          setDynamicTicketStats(null);
        }
      } finally {
        if (!abort) setIsLoadingDynamic(false);
      }
    };

    run();
    return () => {
      abort = true;
      if (timeout) clearTimeout(timeout);
    };
  }, [
    isIntentsDrilldown,
    accessToken,
    selectedRunId,
    globalFilter.intents,
    globalFilter.sub_intents,
  ]);

  // Choose dynamic vs backend-provided items and stats
  const sourceItems = isIntentsDrilldown
    ? Array.isArray(dynamicItems)
      ? dynamicItems
      : []
    : Array.isArray(dynamicItems)
      ? dynamicItems
      : chart.chart_data?.items || [];
  const sourceTicketStats = isIntentsDrilldown
    ? dynamicTicketStats || {
        total_examined: 0,
        tickets_with_signal: 0,
        percentage_with_signal: 0,
      }
    : dynamicTicketStats ||
      chart.chart_data?.ticket_statistics || {
        total_examined: 0,
        tickets_with_signal: 0,
        percentage_with_signal: 0,
      };

  // Transform data for WaterfallChart
  const chartData = React.useMemo<ChartInsightItem[]>(() => {
    if (!sourceItems || !Array.isArray(sourceItems)) return [];

    return sourceItems.map((insight) => ({
      name: insight.title,
      base_value: sourceTicketStats?.percentage_with_signal,
      value: insight.expected_improvement,
      description: insight.description,
      ticketCount: insight.ticket_ids?.length || 0,
      direction: InsightImprovementDirection.DECREASE,
    }));
  }, [sourceItems, sourceTicketStats?.percentage_with_signal]);

  const handleItemClick = (item: ChartInsightItem, index: number) => {
    // Simply navigate to insights page - the inline view will handle selection
    router.push('/insights');
  };

  const selectorSlot = isIntentsDrilldown ? (
    <Select value={selectedInsightId} onValueChange={(v) => setSelectedInsightId(v)}>
      <SelectTrigger className="h-8 w-[200px] bg-background-secondary text-xs">
        <SelectValue placeholder="Select insight" />
      </SelectTrigger>
      <SelectContent>
        {insights.map((i) => (
          <SelectItem key={i.id} value={i.id}>
            {i.name}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  ) : undefined;

  // Determine loading state for drilldown preview
  const showLoading = isIntentsDrilldown && (isLoadingDynamic || dynamicItems === null);

  // Compute header: prefer selected insight's name, else chart label
  const headerTitle = insights.find((i) => i.id === selectedInsightId)?.name || 'Insights';

  if (!showLoading && !chartData.length) {
    return (
      <div className="h-full">
        {selectorSlot && <div className="p-2 flex justify-end">{selectorSlot}</div>}
        <NoResults height={400} />
      </div>
    );
  }

  return (
    <div className="h-full">
      <WaterfallChart
        data={chartData}
        ticket_statistics={sourceTicketStats}
        header={headerTitle}
        height={400}
        isLoading={showLoading}
        onItemClick={isIntentsDrilldown ? undefined : handleItemClick}
        rightSlot={selectorSlot}
      />
    </div>
  );
};
