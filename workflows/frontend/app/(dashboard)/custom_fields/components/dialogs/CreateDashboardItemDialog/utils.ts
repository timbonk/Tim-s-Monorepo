import { useCallback, useState } from 'react';
import { ChartsFormat, DashboardChart } from '@/app/utils/charts';
import {
  DashboardItemFormData,
  DimensionSize,
  ChartBuilderState,
  ChartType,
  GraphType,
  StatType,
  Percentile,
  GraphTypes,
  Percentiles,
  DashboardItemType,
} from './types';
import { DIMENSION_MAP, DEFAULT_FIELD_VALUE, PercentileField } from './constants';
import { DEFAULT_VALUES, DEFAULT_CHART_PROPERTIES } from './CreateDashboardItemDialog';

export const dimensionToSize = (w: number, h: number): DimensionSize => {
  for (const [size, dimensions] of Object.entries(DIMENSION_MAP)) {
    if (dimensions.w === w && dimensions.h === h) {
      return size as 'small' | 'medium' | 'large';
    }
  }

  return 'custom';
};

export const useCreateDashboardModalState = () => {
  const [isOpen, setIsOpen] = useState<boolean>(false);
  const toggleDialogue = useCallback(() => setIsOpen((current) => !current), []);
  return { isOpen, toggleDialogue };
};

export const getItemTypeFromChartType = (chartType: ChartType): DashboardItemType => {
  return GraphTypes.includes(chartType as GraphType)
    ? DashboardItemType.GRAPH
    : DashboardItemType.STAT;
};

export const detectSystemHealthChart = (chart: ChartsFormat | null): boolean => {
  return chart?.filters?.some((filter) => filter.field === 'health_status') ?? false;
};

export const getEffectiveChartType = (chart: ChartsFormat | null): string => {
  if (!chart) return '';
  return detectSystemHealthChart(chart) ? 'system_health' : chart.chart_type;
};

export const chartsFormatToChartTypeFormProps = (
  chart: ChartsFormat | null,
): Partial<DashboardItemFormData> => {
  if (!chart) return DEFAULT_VALUES;

  const effectiveChartType = getEffectiveChartType(chart);
  const itemType = getItemTypeFromChartType(effectiveChartType as ChartType);

  // Check if the chart type is a percentile value (p50, p90, p95)
  // The backend now preserves the original chart_type from the database
  const isPercentileValue =
    effectiveChartType === DashboardChart.P50 ||
    effectiveChartType === DashboardChart.P90 ||
    effectiveChartType === DashboardChart.P95;

  // For percentile line charts, use the optional.percentile field from backend
  // This replaces hacky title parsing
  let percentileValue: Percentile | undefined = undefined;

  if (isPercentileValue) {
    // Metric cards (P50/P90/P95 stat type)
    percentileValue = effectiveChartType as Percentile;
  } else if (chart.optional?.percentile) {
    // Line charts with percentile aggregation (from optional field)
    percentileValue = chart.optional.percentile as Percentile;
  }

  // For percentage line charts, use the optional.y_axis_percentage field from backend
  const percentageValue = chart.optional?.y_axis_percentage === true;

  const result = {
    title: chart.title ?? '',
    itemType,
    graphType: itemType === DashboardItemType.GRAPH ? (effectiveChartType as GraphType) : undefined,
    // For percentile charts, set metricType to "percentile", not the actual value
    metricType:
      itemType === DashboardItemType.STAT
        ? isPercentileValue
          ? 'percentile'
          : (effectiveChartType as StatType)
        : undefined,
    // Set the actual percentile value (p50, p90, p95) in percentileValue
    percentileValue,
    // Set percentage value for line charts
    percentageValue,
    dimensionSize: dimensionToSize(chart.width, chart.height),
    position: { x: chart.position_x, y: chart.position_y, w: chart.width, h: chart.height },
  };

  return result;
};

// Helper function to convert boolean values to strings for display
const convertFilterValue = (field: string, value: any): string | undefined => {
  if (value === undefined || value === null) return undefined;

  // Convert boolean values to strings for specific fields
  if (field === 'is_amazon_connect' || field === 'sms_success') {
    if (typeof value === 'boolean') {
      return value ? 'True' : 'False';
    } else if (typeof value === 'string') {
      // Normalize string values to match backend's capitalization
      const lowerValue = value.toLowerCase();
      if (lowerValue === 'true') {
        return 'True';
      } else if (lowerValue === 'false') {
        return 'False';
      }
    }
  }

  return String(value);
};

// Helper function to determine if a filter should be treated as a chart field or as a filter
const shouldTreatAsFilter = (filter: any): boolean => {
  // If the filter has a value, it should be treated as a filter
  return filter.values && filter.values.length > 0;
};

export const chartsFormatToChartProperties = (
  chart: ChartsFormat | null,
): Partial<ChartBuilderState> => {
  if (!chart) return DEFAULT_CHART_PROPERTIES;

  const effectiveChartType = getEffectiveChartType(chart);
  const itemType = getItemTypeFromChartType(effectiveChartType as ChartType);
  if (itemType === DashboardItemType.GRAPH) {
    // Special handling for column charts
    if (effectiveChartType === DashboardChart.COLUMN) {
      // For column charts, separate filters that should be treated as chart fields vs additional filters
      const chartFields: any[] = [];
      const additionalFilters: any[] = [];

      chart.filters.forEach((filter) => {
        if (shouldTreatAsFilter(filter)) {
          // If filter has a value, treat it as a filter
          additionalFilters.push({
            primaryValue: filter.field,
            secondaryValue: convertFilterValue(filter.field, filter.values?.[0]),
          });
        } else {
          // If filter has no value, treat it as a chart field
          chartFields.push(filter);
        }
      });

      // For column charts, the first chart field is the secondary field (measure)
      // If no chart fields, use the first filter as secondary field
      const secondaryField = chartFields[0] || chart.filters[0];

      // For column charts with two groupings, the second grouping field is determined by the backend logic:
      // - If a field has values, it's treated as a filter
      // - If a field has no values, it's treated as the second grouping field
      let nestedGroupBy = undefined;

      // Look for fields that have no values (these are the grouping fields)
      const groupingFields = chart.filters.filter(
        (filter) => !filter.values || filter.values.length === 0,
      );

      if (groupingFields.length > 1) {
        // The second grouping field (after created_at) is the nested group by
        nestedGroupBy = groupingFields[1]?.field;
      }

      return {
        primaryField: {
          primaryValue: 'created_at', // Group By is hardcoded for column charts
          secondaryValue: undefined,
        },
        secondaryField: {
          primaryValue: secondaryField?.field,
          secondaryValue: secondaryField?.values?.[0]
            ? convertFilterValue(secondaryField.field, secondaryField.values[0])
            : undefined,
        },
        nestedGroupBy,
        additionalFilters: additionalFilters.length > 0 ? additionalFilters : [DEFAULT_FIELD_VALUE],
        is_show_legend: chart.is_show_legend,
        is_show_prior_period: chart.is_show_prior_period,
        metricTypes:
          chart.metric_types && chart.metric_types.length > 0
            ? chart.metric_types!.map((metric) => ({ primaryValue: metric }))
            : [DEFAULT_FIELD_VALUE],
      };
    }

    // For other graph types (including line charts)
    // Separate filters that should be treated as chart fields vs additional filters
    const chartFields: any[] = [];
    const additionalFilters: any[] = [];

    chart.filters.forEach((filter) => {
      if (shouldTreatAsFilter(filter)) {
        // If filter has a value, treat it as a filter
        additionalFilters.push({
          primaryValue: filter.field,
          secondaryValue: convertFilterValue(filter.field, filter.values?.[0]),
        });
      } else {
        // If filter has no value, treat it as a chart field
        chartFields.push(filter);
      }
    });

    const baseConfig = {
      primaryField: chartFields[0]
        ? {
            primaryValue: chartFields[0].field,
            secondaryValue: undefined,
          }
        : DEFAULT_FIELD_VALUE,
      secondaryField: chartFields[1]
        ? {
            primaryValue: chartFields[1].field,
            secondaryValue: undefined,
          }
        : DEFAULT_FIELD_VALUE,
      additionalFilters: additionalFilters.length > 0 ? additionalFilters : [DEFAULT_FIELD_VALUE],
      is_show_legend: chart.is_show_legend,
      is_show_prior_period: chart.is_show_prior_period,
    };

    // Include metricTypes if the chart has metric_types defined
    if (chart.metric_types !== undefined) {
      return {
        ...baseConfig,
        metricTypes:
          chart.metric_types && chart.metric_types.length > 0
            ? chart.metric_types!.map((metric) => ({ primaryValue: metric }))
            : [DEFAULT_FIELD_VALUE],
      };
    }

    return baseConfig;
  }

  // For stats, handle primary fields and filters separately
  if (effectiveChartType === DashboardChart.AVERAGE) {
    // Determine which field was used for averaging. Support duration_seconds and new giga fields.
    const averageFields = ['duration_seconds', 'average_latency', 'p95_latency'];
    const primaryFilter = chart.filters.find((filter) => averageFields.includes(filter.field));
    const additionalFilters = chart.filters.filter(
      (filter) => !averageFields.includes(filter.field),
    );

    return {
      primaryField: primaryFilter
        ? {
            primaryValue: primaryFilter.field,
            secondaryValue: undefined,
          }
        : DEFAULT_FIELD_VALUE,
      secondaryField: DEFAULT_FIELD_VALUE,
      additionalFilters:
        additionalFilters.length > 0
          ? additionalFilters.map((filter) => ({
              primaryValue: filter.field,
              secondaryValue: convertFilterValue(filter.field, filter.values?.[0]),
            }))
          : [DEFAULT_FIELD_VALUE],
      is_show_legend: chart.is_show_legend,
      is_show_prior_period: chart.is_show_prior_period,
    };
  }

  // For percentile charts (p50, p90, p95), handle primary fields like AVERAGE
  if (
    [DashboardChart.P50, DashboardChart.P90, DashboardChart.P95].includes(
      effectiveChartType as DashboardChart,
    )
  ) {
    // Determine which field to calculate percentile on
    const percentileFields = [
      PercentileField.API_DURATION_MS,
      PercentileField.CALL_DURATION_PERCENTILE,
    ];
    const primaryFilter = chart.filters.find((filter) =>
      percentileFields.includes(filter.field as PercentileField),
    );
    const additionalFilters = chart.filters.filter(
      (filter) => !percentileFields.includes(filter.field as PercentileField),
    );

    return {
      primaryField: primaryFilter
        ? {
            primaryValue: primaryFilter.field,
            secondaryValue: undefined,
          }
        : DEFAULT_FIELD_VALUE,
      secondaryField: DEFAULT_FIELD_VALUE,
      additionalFilters:
        additionalFilters.length > 0
          ? additionalFilters.map((filter) => ({
              primaryValue: filter.field,
              secondaryValue: convertFilterValue(filter.field, filter.values?.[0]),
            }))
          : [DEFAULT_FIELD_VALUE],
      is_show_legend: chart.is_show_legend,
      is_show_prior_period: chart.is_show_prior_period,
    };
  }

  // This stat has no primary field - treat all filters as additional filters
  const additionalFilters =
    chart.filters.length > 0
      ? chart.filters.map((filter) => ({
          primaryValue: filter.field,
          secondaryValue: convertFilterValue(filter.field, filter.values?.[0]),
        }))
      : [DEFAULT_FIELD_VALUE];

  return {
    primaryField: DEFAULT_FIELD_VALUE,
    secondaryField: DEFAULT_FIELD_VALUE,
    additionalFilters,
    is_show_legend: chart.is_show_legend,
    is_show_prior_period: chart.is_show_prior_period,
  };
};
