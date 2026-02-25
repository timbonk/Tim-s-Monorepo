'use client';

import React, { useCallback, useEffect, useMemo } from 'react';
import { useForm, FormProvider, Controller } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import * as z from 'zod';
import {
  Loader2,
  Settings,
  Layout,
  Calendar,
  Filter,
  Plus,
  X,
  Maximize,
  Minimize,
  BarChart,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';
import { Chart, ChartsFormat, DashboardChart } from '@/app/utils/charts';
import {
  useCreateOrUpdateChart,
  useDashboardChartPreview,
  useDeleteChart,
  useGetAvailableChartFieldsAndData,
} from '@/app/(dashboard)/dashboard/page.state';
import { Text } from '@/components/typography/brand';
import { toast } from 'sonner';
import { CreateOrUpdateChartBody, Position } from '@/app/(dashboard)/dashboard/actions';
import { Card } from '@/components/ui/card';
import { getChartHeight } from '@/app/(dashboard)/dashboard/components/charts/chartUtils';

import {
  DIMENSION_MAP,
  DEFAULT_FIELD_VALUE,
  CHART_TYPE_TO_ICON,
  PercentileField,
} from './constants';
import { chartsFormatToChartProperties, chartsFormatToChartTypeFormProps } from './utils';
import {
  DashboardItemFormData,
  DashboardItemType,
  ChartBuilderState,
  ChartType,
  GraphChartDetailConfig,
  StatChartDetailConfig,
  GraphTypes,
  StatTypes,
  Percentiles,
  DimensionSizes,
} from './types';
import RenderChartTypeFields from './RenderChartTypeFields';
import RenderChartBuilderFields from './RenderChartBuilderFields';
import { DashboardMetric } from '@/app/(dashboard)/dashboard/components/charts/DashboardMetric';
import { DashboardMultiSelectBarChart } from '@/app/(dashboard)/dashboard/components/charts/DashboardMultiSelectBarChart';
import { DashboardPieChart } from '@/app/(dashboard)/dashboard/components/charts/DashboardPieChart';
import { DashboardLineChart } from '@/app/(dashboard)/dashboard/components/charts/DashboardLineChart';
import { DashboardDistributionTable } from '@/app/(dashboard)/dashboard/components/charts/DashboardDistributionTable';
import { ChartSkeleton } from '@/components/charts/components/ChartSkeleton';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import { ErrorMessage } from '@hookform/error-message';
import ErrorMessageText from './ErrorMessageText';
import SelectionGroup, { LABEL_OVERRIDES } from './SelectionGroup';
import { Checkbox } from '@/components/ui/checkbox';
import { cn } from '@/lib/utils';

export interface CreateDashboardItemDialogProps {
  isOpen: boolean;
  onClose: () => void;
  selectedChart: ChartsFormat | null;
  viewId: string;
}

export const DEFAULT_VALUES: Partial<DashboardItemFormData> = {
  title: undefined,
  itemType: DashboardItemType.GRAPH,
  graphType: DashboardChart.BAR,
  metricType: DashboardChart.TOTAL,
  percentileValue: undefined,
  percentageValue: undefined,
  dimensionSize: DimensionSizes[1], // "medium"
};

export const DEFAULT_CHART_PROPERTIES: ChartBuilderState = {
  primaryField: DEFAULT_FIELD_VALUE,
  secondaryField: DEFAULT_FIELD_VALUE,
  additionalFilters: [DEFAULT_FIELD_VALUE],
  is_show_legend: true,
  is_show_prior_period: false,
  metricTypes: [DEFAULT_FIELD_VALUE],
};

export const getChartComponent = (chart: Chart, height: number): React.ReactNode | null => {
  let chartComponent: React.ReactNode = null;

  switch (chart.type) {
    case DashboardChart.PERCENTAGE:
    case DashboardChart.TOTAL:
    case DashboardChart.AVERAGE:
    case DashboardChart.P50:
    case DashboardChart.P90:
    case DashboardChart.P95:
      chartComponent = <DashboardMetric type={chart.type} chart={chart.data} />;
      break;
    case DashboardChart.BAR:
      chartComponent = (
        <DashboardMultiSelectBarChart
          chart={chart.data}
          title={chart.title}
          isShowLegend={chart.is_show_legend}
          isHorizontal
          height={height}
        />
      );
      break;
    case DashboardChart.PIE:
      chartComponent = (
        <DashboardPieChart
          chart={chart.data}
          title={chart.title}
          isShowLegend={chart.is_show_legend}
          height={height}
        />
      );
      break;
    case DashboardChart.LINE:
      chartComponent = (
        <DashboardLineChart
          chart={chart.data}
          title={chart.title}
          isShowLegend={chart.is_show_legend}
          height={height}
        />
      );
      break;
    case DashboardChart.DISTRIBUTION_TABLE:
      chartComponent = <DashboardDistributionTable chart={chart.data} title={chart.title} />;
      break;
    case DashboardChart.COLUMN:
      chartComponent = (
        <DashboardMultiSelectBarChart
          chart={chart.data}
          title={chart.title}
          isShowLegend={chart.is_show_legend}
          height={height}
        />
      );
      break;
    default:
      console.error(`Unknown chart type: ${chart.type}`);
      chartComponent = null;
  }
  return chartComponent;
};

const dashboardItemFormSchema = z
  .object({
    title: z.string().min(1, { message: 'Title cannot be empty.' }),
    itemType: z.string().min(1, { message: 'Item type cannot be empty.' }) as z.ZodType<
      'graph' | 'stat'
    >,
    graphType: z.optional(z.enum(GraphTypes)),
    metricType: z.optional(z.enum([...StatTypes, ...Percentiles])),
    percentileValue: z.optional(z.enum(Percentiles)),
    percentageValue: z.optional(z.boolean()),
    dimensionSize: z.optional(z.enum(DimensionSizes)),
    position: z
      .object({
        x: z.number().optional(),
        y: z.number().optional(),
        w: z.number().min(1, 'Width must be at least 1').max(12, 'Width cannot exceed 12'),
        h: z.number().min(1, 'Height must be at least 1').max(12, 'Height cannot exceed 12'),
      })
      .optional(),
  })
  .superRefine((data, ctx) => {
    if (
      data.dimensionSize === DimensionSizes[3] && // "custom"
      (data.position?.w === undefined || data.position.h === undefined)
    ) {
      if (data.position?.w === undefined) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          message: 'Width is required for custom dimensions.',
          path: ['position.w'],
        });
      }
      if (data.position?.h === undefined) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          message: 'Height is required for custom dimensions.',
          path: ['position.h'],
        });
      }
    }
    if (!data.graphType && !data.metricType) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        message: 'Either Graph Type or Metric Type must be selected.',
        path: ['graphType'],
      });
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        message: 'Either Graph Type or Metric Type must be selected.',
        path: ['metricType'],
      });
    }
    if (data.metricType === 'percentile' && !data.percentileValue) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        message: "Percentile value is required when metric type is 'percentile'.",
        path: ['percentileValue'],
      });
    }
  });

const CreateDashboardItemDialog = ({
  isOpen,
  onClose,
  selectedChart,
  viewId,
}: CreateDashboardItemDialogProps) => {
  const isEditMode = Boolean(selectedChart);
  const { data: chartFormStructure, isLoading, error } = useGetAvailableChartFieldsAndData();
  const { mutateAsync, isPending: isSubmitting } = useCreateOrUpdateChart();
  const chartTypeFormProps = useForm<DashboardItemFormData>({
    defaultValues: selectedChart ? chartsFormatToChartTypeFormProps(selectedChart) : DEFAULT_VALUES,
    mode: 'onSubmit',
    resolver: zodResolver(dashboardItemFormSchema),
    criteriaMode: 'all',
  });
  const { reset: resetChartTypeForm } = chartTypeFormProps;
  const chartPropertiesFormProps = useForm<ChartBuilderState>({
    defaultValues: chartsFormatToChartProperties(selectedChart),
    mode: 'onSubmit',
    criteriaMode: 'all',
  });
  const { reset: resetChartPropertiesForm } = chartPropertiesFormProps;
  const { mutateAsync: deleteChart } = useDeleteChart();

  const itemType = chartTypeFormProps.watch('itemType');
  const graphType = chartTypeFormProps.watch('graphType');
  const metricType = chartTypeFormProps.watch('metricType');
  const percentileValue = chartTypeFormProps.watch('percentileValue');
  const chartType = itemType === DashboardItemType.GRAPH ? graphType : metricType;

  // For percentile charts, the effective chart type is the percentile value
  // This should match what gets sent to the backend in transformFormDataToChartBody
  const effectiveChartType =
    itemType === DashboardItemType.STAT && metricType === 'percentile'
      ? percentileValue || 'percentile' // Use "percentile" as fallback, not chartType
      : chartType;

  // Create a stable key that changes when chart type changes
  const chartKey = `${itemType}-${effectiveChartType}`;

  // Track the previous chart type to detect when switching chart types in edit mode
  const [previousChartType, setPreviousChartType] = React.useState<ChartType | undefined>(
    undefined,
  );
  // Track previous item type to detect switches
  const [previousItemType, setPreviousItemType] = React.useState<'graph' | 'stat' | undefined>(
    undefined,
  );
  // Track if we've initialized the form for editing
  const [hasInitializedEdit, setHasInitializedEdit] = React.useState(false);

  // Ensure defaults are set when dialog opens for new charts
  useEffect((): void | (() => void) => {
    if (isOpen && !isEditMode && !selectedChart && !graphType && !metricType) {
      // Small delay to ensure form is ready
      const timer = setTimeout(() => {
        if (itemType === DashboardItemType.GRAPH) {
          chartTypeFormProps.setValue('graphType', DashboardChart.BAR, {
            shouldValidate: false,
          });
        } else if (itemType === DashboardItemType.STAT) {
          chartTypeFormProps.setValue('metricType', DashboardChart.TOTAL, {
            shouldValidate: false,
          });
        }
      }, 10);
      return () => clearTimeout(timer);
    }
  }, [isOpen, isEditMode, selectedChart, itemType, graphType, metricType, chartTypeFormProps]);

  // Set default selections when switching between graph and stat
  useEffect(() => {
    if (itemType) {
      // Handle switching between item types (user clicked on graph/stat tab)
      if (previousItemType !== undefined && itemType !== previousItemType) {
        // User is actively switching between graph and stat
        if (itemType === DashboardItemType.GRAPH) {
          // Clear stat-related fields
          chartTypeFormProps.setValue('metricType', undefined, {
            shouldDirty: false,
          });
          chartTypeFormProps.setValue('percentileValue', undefined, {
            shouldDirty: false,
          });

          // Always set default when switching to graph
          setTimeout(() => {
            chartTypeFormProps.setValue('graphType', DashboardChart.BAR, {
              shouldDirty: false,
              shouldValidate: false,
            });
          }, 0);
        } else if (itemType === DashboardItemType.STAT) {
          // Clear graph-related fields
          chartTypeFormProps.setValue('graphType', undefined, {
            shouldDirty: false,
          });

          setTimeout(() => {
            chartTypeFormProps.setValue('metricType', DashboardChart.TOTAL, {
              shouldDirty: false,
              shouldValidate: false,
            });
          }, 0);
        }
      } else if (
        !isEditMode &&
        previousItemType === undefined &&
        !hasInitializedEdit &&
        !selectedChart
      ) {
        // Initial render for new charts only (not when editing)
        if (itemType === DashboardItemType.GRAPH && !chartTypeFormProps.getValues('graphType')) {
          chartTypeFormProps.setValue('graphType', DashboardChart.BAR, {
            shouldDirty: false,
            shouldValidate: false,
          });
        } else if (
          itemType === DashboardItemType.STAT &&
          !chartTypeFormProps.getValues('metricType')
        ) {
          chartTypeFormProps.setValue('metricType', DashboardChart.TOTAL, {
            shouldDirty: false,
            shouldValidate: false,
          });
        }
      }
      setPreviousItemType(itemType);
    }
  }, [itemType, previousItemType, isEditMode, chartTypeFormProps]);

  // Set default percentile value when percentile is selected without a value
  useEffect(() => {
    if (itemType === DashboardItemType.STAT && metricType === 'percentile' && !percentileValue) {
      // When creating new chart or switching to percentile, set p95 as default
      // For edit mode, this only runs if percentileValue wasn't loaded from the existing chart
      chartTypeFormProps.setValue('percentileValue', DashboardChart.P95, {
        shouldValidate: false,
      });
    }
  }, [itemType, metricType, percentileValue, chartTypeFormProps]);

  // Watch primary field value outside useEffect for proper dependency tracking
  const primaryFieldValue = chartPropertiesFormProps.watch('primaryField')?.primaryValue;

  // Only call_duration_percentile supports percentile aggregations (P50/P90/P95)
  const supportsPercentile = primaryFieldValue === PercentileField.CALL_DURATION_PERCENTILE;

  // Clear percentile value when primary field changes away from percentile-supporting fields (LINE charts only)
  useEffect(() => {
    if (itemType === DashboardItemType.GRAPH && graphType === DashboardChart.LINE) {
      // If user switches away from call_duration_percentile, clear percentileValue
      if (!supportsPercentile && percentileValue) {
        chartTypeFormProps.setValue('percentileValue', undefined, {
          shouldValidate: false,
        });
      }
    }
  }, [itemType, graphType, supportsPercentile, percentileValue, chartTypeFormProps]);

  useEffect((): void | (() => void) => {
    // Only reset forms when dialog opens or selectedChart changes
    // This runs ONCE when the dialog opens, not when switching chart types
    if (selectedChart && !hasInitializedEdit) {
      // Mark that we're initializing for edit
      setHasInitializedEdit(true);
      const formData = chartsFormatToChartTypeFormProps(selectedChart);
      const chartProperties = chartsFormatToChartProperties(selectedChart);

      // Longer delay to ensure this runs after any default setting logic
      const timer = setTimeout(() => {
        resetChartTypeForm(formData);
        resetChartPropertiesForm(chartProperties);

        // Reset the flag after initialization
        setTimeout(() => setHasInitializedEdit(false), 200);
      }, 100);
      return () => clearTimeout(timer);
    } else if (!selectedChart) {
      // For new charts, ensure defaults are set
      resetChartTypeForm(DEFAULT_VALUES);
      resetChartPropertiesForm(DEFAULT_CHART_PROPERTIES);
      setHasInitializedEdit(false);
    }
  }, [selectedChart?.id, hasInitializedEdit, resetChartTypeForm, resetChartPropertiesForm]);

  useEffect(() => {
    // Check if we're switching chart types in edit mode
    const isSwitchingChartType =
      isEditMode && selectedChart && previousChartType && previousChartType !== chartType;

    // Also detect switching between different chart types within same item type
    // (No longer needed since we use key prop to force remount)

    if (isSwitchingChartType) {
      // Simple logic: preserve what's possible, delete what's not
      const currentFormData = chartPropertiesFormProps.getValues();
      // For percentile charts, use "percentile" as the config key, not the specific value
      const isCurrentPercentile =
        metricType === 'percentile' ||
        [DashboardChart.P50, DashboardChart.P90, DashboardChart.P95].includes(
          chartType as DashboardChart,
        );
      const isPreviousPercentile = [
        DashboardChart.P50,
        DashboardChart.P90,
        DashboardChart.P95,
      ].includes(previousChartType as DashboardChart);

      const newConfigKey = isCurrentPercentile ? 'percentile' : chartType;
      const previousConfigKey = isPreviousPercentile ? 'percentile' : previousChartType;
      const newConfig =
        newConfigKey && chartFormStructure?.[newConfigKey as keyof typeof chartFormStructure];
      const previousConfig =
        previousConfigKey &&
        chartFormStructure?.[previousConfigKey as keyof typeof chartFormStructure];

      // Create a new form state that preserves compatible fields
      const preservedFormData: ChartBuilderState = {
        primaryField: DEFAULT_FIELD_VALUE,
        secondaryField: DEFAULT_FIELD_VALUE,
        additionalFilters: [DEFAULT_FIELD_VALUE],
        is_show_legend: currentFormData.is_show_legend || false,
        is_show_prior_period: currentFormData.is_show_prior_period || false,
        metricTypes: currentFormData.metricTypes || [DEFAULT_FIELD_VALUE],
      };

      // Preserve primary field if it exists in the new chart type
      if (
        newConfig &&
        typeof newConfig === 'object' &&
        'primary_field' in newConfig &&
        currentFormData.primaryField?.primaryValue &&
        newConfig.primary_field &&
        typeof newConfig.primary_field === 'object' &&
        currentFormData.primaryField.primaryValue in newConfig.primary_field
      ) {
        preservedFormData.primaryField = currentFormData.primaryField;
      }

      // Preserve secondary field if it exists in the new chart type
      if (
        newConfig &&
        typeof newConfig === 'object' &&
        'secondary_field' in newConfig &&
        currentFormData.secondaryField?.primaryValue
      ) {
        // Check if the secondary field is available in the new config
        const secondaryFieldAvailable =
          newConfig.secondary_field &&
          typeof newConfig.secondary_field === 'object' &&
          Object.keys(newConfig.secondary_field).some(
            (key) => key === currentFormData.secondaryField?.primaryValue || key === 'all',
          );
        if (secondaryFieldAvailable) {
          preservedFormData.secondaryField = currentFormData.secondaryField;
        }
      }

      // Preserve additional filters that are still valid
      if (
        newConfig &&
        typeof newConfig === 'object' &&
        'chart_filters' in newConfig &&
        newConfig.chart_filters &&
        typeof newConfig.chart_filters === 'object' &&
        currentFormData.additionalFilters
      ) {
        const validFilters = currentFormData.additionalFilters.filter(
          (filter) => filter.primaryValue && filter.primaryValue in newConfig.chart_filters,
        );

        preservedFormData.additionalFilters =
          validFilters.length > 0 ? validFilters : [DEFAULT_FIELD_VALUE];
      } else {
        preservedFormData.additionalFilters = [DEFAULT_FIELD_VALUE];
      }

      resetChartPropertiesForm(preservedFormData);
    }
    // For new charts, don't reset the form when chartType changes to preserve user input

    // Update the previous chart type
    setPreviousChartType(chartType);
  }, [
    chartType,
    resetChartPropertiesForm,
    selectedChart,
    isEditMode,
    previousChartType,
    chartFormStructure,
    chartPropertiesFormProps,
  ]);

  const dialogTitle = isEditMode ? 'Edit Chart' : 'Add New Chart';
  const submitButtonText = isEditMode ? 'Save Changes' : 'Create Chart';
  const submitButtonLabel = isSubmitting
    ? isEditMode
      ? 'Saving...'
      : 'Creating...'
    : submitButtonText;

  // For percentile charts, we need to look up config using "percentile", not the specific value
  const configKey = metricType === 'percentile' ? 'percentile' : chartType;
  const config = configKey && chartFormStructure?.[configKey as keyof typeof chartFormStructure];
  const typedConfig =
    config && typeof config === 'object' && !Array.isArray(config)
      ? (config as GraphChartDetailConfig | StatChartDetailConfig)
      : undefined;

  const handleClose = useCallback(() => {
    onClose();
    // Reset forms to initial default state (not based on selectedChart)
    resetChartTypeForm(DEFAULT_VALUES);
    resetChartPropertiesForm(DEFAULT_CHART_PROPERTIES);
  }, [onClose, resetChartTypeForm, resetChartPropertiesForm]);

  // Helper function to convert string values back to appropriate types for backend
  const convertValueForBackend = (field: string, value: string | undefined): any => {
    if (value === undefined || value === null) return undefined;
    return value;
  };

  const transformFormDataToChartBody = useCallback(
    (
      chartTypeFormData: DashboardItemFormData,
      chartPropertiesFormData: ChartBuilderState,
      currentConfig: GraphChartDetailConfig | StatChartDetailConfig | undefined,
      currentChartType: ChartType | undefined,
      currentItemType: 'graph' | 'stat',
      currentViewId: string,
    ): CreateOrUpdateChartBody => {
      const {
        title,
        dimensionSize,
        position,
        percentileValue,
        percentageValue,
        graphType,
        metricType,
      } = chartTypeFormData; // Added graphType, metricType
      const {
        primaryField,
        additionalFilters,
        secondaryField,
        is_show_legend,
        is_show_prior_period,
        metricTypes: propMetricTypes,
      } = chartPropertiesFormData; // Renamed metricTypes
      const filters: CreateOrUpdateChartBody['filters'] = [];

      // For stats, treat fields as filters
      if (currentItemType === DashboardItemType.STAT) {
        // Average stats: let the user-selected primary field drive the average-by,
        // falling back to duration_seconds if nothing selected
        if (currentChartType === DashboardChart.AVERAGE) {
          const averageByField =
            currentConfig?.primary_field &&
            primaryField?.primaryValue &&
            Object.keys(currentConfig.primary_field || {}).includes(primaryField.primaryValue)
              ? primaryField.primaryValue
              : 'duration_seconds';

          filters.push({
            field: averageByField,
            values: undefined,
          });
        }

        // Percentile stats (P50, P90, P95): let the user-selected primary field drive what to measure
        if (metricType === 'percentile' && percentileValue) {
          const percentileField =
            currentConfig?.primary_field &&
            primaryField?.primaryValue &&
            Object.keys(currentConfig.primary_field || {}).includes(primaryField.primaryValue)
              ? primaryField.primaryValue
              : PercentileField.API_DURATION_MS; // Default for backward compat

          filters.push({
            field: percentileField,
            values: undefined,
          });
        }
      } else if (currentChartType === DashboardChart.COLUMN) {
        // For column charts, the secondary field (Measure) should be the first filter for grouping
        // The primary field (created_at) is used as the time axis, not as a filter
        if (
          currentConfig?.secondary_field &&
          Object.keys(currentConfig.secondary_field).length > 0 &&
          secondaryField?.primaryValue
        ) {
          filters.push({
            field: secondaryField.primaryValue,
            values: secondaryField.secondaryValue ? [secondaryField.secondaryValue] : undefined,
          });
        }
        // NEW: If secondaryField is repeat_session and nestedGroupBy is set, add as second grouping
        if (
          secondaryField?.primaryValue === 'repeat_session' &&
          chartPropertiesFormData.nestedGroupBy
        ) {
          filters.push({
            field: chartPropertiesFormData.nestedGroupBy,
            values: undefined,
          });
        }
      } else if (currentChartType === DashboardChart.LINE) {
        // For line charts, the first two fields (X-axis and Y-axis) should not have values
        // Only additional filters can have values

        // Check if this is a percentile line chart (user explicitly selected a percentile)
        const isPercentileLineChart = percentileValue !== undefined;

        // Only call_duration_percentile supports percentile aggregations
        const isValidPercentileChart =
          isPercentileLineChart &&
          primaryField?.primaryValue === PercentileField.CALL_DURATION_PERCENTILE;

        if (isValidPercentileChart) {
          // Percentile mode: user selected call_duration_percentile as primary
          // Use created_at as X-axis and call_duration_percentile as the percentile measure
          filters.push({ field: 'created_at', values: undefined });
          filters.push({
            field: primaryField.primaryValue,
            values: undefined,
          });
        } else {
          // Regular line chart mode: use primary and secondary fields normally
          if (
            currentConfig?.primary_field &&
            Object.keys(currentConfig.primary_field).length > 0 &&
            primaryField?.primaryValue
          ) {
            filters.push({
              field: primaryField.primaryValue,
              values: undefined, // X-axis field should not have values
            });
          }

          if (
            currentConfig?.secondary_field &&
            Object.keys(currentConfig.secondary_field).length > 0 &&
            secondaryField?.primaryValue
          ) {
            // Regular line chart mode: use secondary field for Y-axis/grouping
            filters.push({
              field: secondaryField.primaryValue,
              values: undefined, // Y-axis/grouping field should not have values
            });
          }
        }
      } else if (currentChartType === DashboardChart.DISTRIBUTION_TABLE) {
        // For distribution tables, the primary field should not have values (used for grouping)
        // Only additional filters can have values
        if (
          currentConfig?.primary_field &&
          Object.keys(currentConfig.primary_field).length > 0 &&
          primaryField?.primaryValue
        ) {
          filters.push({
            field: primaryField.primaryValue,
            values: undefined, // Primary field should not have values
          });
        }
      } else {
        // For other chart types, use the original logic
        if (
          currentConfig?.primary_field &&
          Object.keys(currentConfig.primary_field).length > 0 &&
          primaryField?.primaryValue
        ) {
          filters.push({
            field: primaryField.primaryValue,
            values: primaryField.secondaryValue ? [primaryField.secondaryValue] : undefined,
          });
        }
        if (
          currentConfig?.secondary_field &&
          Object.keys(currentConfig.secondary_field).length > 0 &&
          secondaryField?.primaryValue
        ) {
          filters.push({
            field: secondaryField.primaryValue,
            values: secondaryField.secondaryValue ? [secondaryField.secondaryValue] : undefined,
          });
        }
      }
      if (
        additionalFilters &&
        additionalFilters.length > 0 &&
        currentConfig?.chart_filters &&
        Object.keys(currentConfig.chart_filters).length > 0
      ) {
        filters.push(
          ...additionalFilters
            .filter((filter) => filter.primaryValue)
            .map((filter) => ({
              field: filter.primaryValue,
              values: filter.secondaryValue
                ? [convertValueForBackend(filter.primaryValue, filter.secondaryValue)]
                : undefined,
            })),
        );
      }

      const newPosition = (
        currentItemType === DashboardItemType.STAT
          ? { w: 3, h: 2, x: 0, y: 99 }
          : dimensionSize === DimensionSizes[3] // "custom"
            ? {
                ...(position || { w: 0, h: 0, x: 0, y: 0 }),
                x: position?.x ?? 0,
                y: position?.y ?? 5,
              }
            : { ...DIMENSION_MAP[dimensionSize], x: 0, y: 5 }
      ) as Position;

      const finalChartType =
        currentItemType === DashboardItemType.GRAPH
          ? graphType
          : metricType! === 'percentile'
            ? percentileValue!
            : metricType;

      // For percentile line charts, include optional.percentile instead of manipulating title
      const isPercentileLineChart =
        currentItemType === DashboardItemType.GRAPH &&
        graphType === DashboardChart.LINE &&
        percentileValue;

      // For percentage line charts, include optional.y_axis_percentage
      const isPercentageLineChart =
        currentItemType === DashboardItemType.GRAPH &&
        graphType === DashboardChart.LINE &&
        percentageValue;

      // Build optional object if either percentile or percentage is set
      const optionalField: { percentile?: string; y_axis_percentage?: boolean } = {};
      if (isPercentileLineChart) {
        optionalField.percentile = percentileValue;
      }
      if (isPercentageLineChart) {
        optionalField.y_axis_percentage = true;
      }

      return {
        chart_type: finalChartType!,
        view_id: currentViewId,
        chart_id: selectedChart?.id, // Include chart_id when editing
        title: title, // No more title manipulation!
        ...(Object.keys(optionalField).length > 0 && { optional: optionalField }), // Include optional if any fields are set
        position: newPosition,
        is_show_legend: !!is_show_legend,
        is_show_prior_period: !!is_show_prior_period,
        filters,
        metric_types: propMetricTypes?.map((metric) => metric.primaryValue).filter(Boolean) as
          | string[]
          | undefined, // Ensure string[]
      };
    },
    [],
  );

  const watchedChartTypeValues = chartTypeFormProps.watch();
  const watchedChartPropertiesValues = chartPropertiesFormProps.watch();

  const chartBody = useMemo(() => {
    if (!chartType || !itemType) return undefined; // Ensure chartType and itemType are defined
    return transformFormDataToChartBody(
      watchedChartTypeValues,
      watchedChartPropertiesValues,
      typedConfig,
      chartType,
      itemType,
      viewId,
    );
  }, [
    watchedChartTypeValues,
    watchedChartPropertiesValues,
    typedConfig,
    chartType,
    itemType,
    viewId,
    transformFormDataToChartBody,
  ]);

  // Only call preview hook for non-system-health charts
  const shouldShowPreview = metricType !== 'system_health';

  // Memoize the preview query key to prevent unnecessary refetches
  const previewQueryKey = useMemo(() => {
    if (!shouldShowPreview || !chartBody) return null;
    return chartBody as CreateOrUpdateChartBody;
  }, [shouldShowPreview, chartBody]);

  const { data: previewData, isLoading: isPreviewLoading } =
    useDashboardChartPreview(previewQueryKey);

  // Check if the form is valid and preview is available
  const isFormValid = useMemo(() => {
    const hasValidChartType = Boolean(chartType);
    const hasValidConfig = Boolean(typedConfig);
    const hasValidChartBody = Boolean(chartBody);
    const hasPreviewData = Boolean(previewData?.chart);

    // For system health charts, we don't need preview data
    const needsPreview = metricType !== 'system_health';
    const hasValidPreview = needsPreview ? hasPreviewData : true;

    // For system health charts, we need custom validation
    if (metricType === 'system_health') {
      // System health charts need: title, position, and at least one filter
      const hasValidTitle = Boolean(chartBody?.title);
      const hasValidPosition = Boolean(chartBody?.position);
      const hasValidFilters = Boolean(chartBody?.filters && chartBody.filters.length > 0);

      // For system health charts, we specifically need the health_status field to be set with a value
      const hasHealthStatusField = chartBody?.filters?.some(
        (filter) =>
          filter.field === 'health_status' &&
          filter.values &&
          filter.values.length > 0 &&
          filter.values[0] &&
          filter.values[0].trim() !== '',
      );

      return (
        hasValidChartType &&
        hasValidConfig &&
        hasValidTitle &&
        hasValidPosition &&
        hasValidFilters &&
        hasHealthStatusField
      );
    }

    // Don't allow submission if the chart has no data (same condition chart components use to show NoResults)
    const chartData = (previewData?.chart as any)?.data?.chart_data;
    const hasEmptyChartData = chartData && chartData.length === 0;
    if (hasEmptyChartData) {
      return false;
    }

    return hasValidChartType && hasValidConfig && hasValidChartBody && hasValidPreview;
  }, [chartType, typedConfig, chartBody, previewData?.chart, metricType]);

  const submitHandler = useCallback(async () => {
    const isChartTypeFormValid = await chartTypeFormProps.trigger();
    const isChartPropertiesFormValid = await chartPropertiesFormProps.trigger();

    if (
      !isChartTypeFormValid ||
      !isChartPropertiesFormValid ||
      !typedConfig ||
      !chartType ||
      !itemType ||
      !isFormValid ||
      isSubmitting
    )
      return;

    const chartTypeFormData = chartTypeFormProps.getValues();
    const chartPropertiesFormData = chartPropertiesFormProps.getValues();
    const chartProps = transformFormDataToChartBody(
      chartTypeFormData,
      chartPropertiesFormData,
      typedConfig,
      chartType,
      itemType,
      viewId,
    );

    try {
      await mutateAsync(chartProps);
      handleClose();
      toast.success(isEditMode ? 'Chart updated successfully' : 'Chart created successfully');
    } catch (error) {
      console.error('Failed to create or update chart:', error);
      toast.error(isEditMode ? 'Failed to update chart' : 'Failed to create chart');
    }
  }, [
    mutateAsync,
    chartType,
    itemType,
    viewId,
    chartPropertiesFormProps,
    chartTypeFormProps,
    config,
    handleClose,
    isEditMode,
    transformFormDataToChartBody,
    isFormValid,
    isSubmitting,
  ]);

  const handleDelete = useCallback(async () => {
    if (!selectedChart) return;
    try {
      await deleteChart(selectedChart?.id);
      handleClose();
      toast.success('Dashboard item deleted successfully');
    } catch (error) {
      toast.error('Failed to delete dashboard item');
    }
  }, [deleteChart, selectedChart, handleClose]);

  const handleSubmit = useCallback(async () => {
    // Trigger validation for both forms
    const isChartTypeFormValid = await chartTypeFormProps.trigger();
    const isChartPropertiesFormValid = await chartPropertiesFormProps.trigger();

    if (
      !isChartTypeFormValid ||
      !isChartPropertiesFormValid ||
      !typedConfig ||
      !chartType ||
      !isFormValid ||
      isSubmitting
    )
      return;

    // Call the submit handler
    await submitHandler();
  }, [
    chartTypeFormProps,
    chartPropertiesFormProps,
    typedConfig,
    chartType,
    isFormValid,
    submitHandler,
    isSubmitting,
  ]);

  let content: null | React.ReactElement = null;
  if (isLoading && !chartFormStructure) {
    content = (
      <div className="flex items-center justify-center h-[90vh]">
        <Loader2 className="animate-spin" size={48} />
      </div>
    );
  } else if (error || !chartFormStructure) {
    content = (
      <div className="flex items-center justify-center h-full">
        <Text variant="heading-3">There was an error loading the chart fields</Text>
      </div>
    );
  } else {
    content = (
      <div className="w-full">
        {/* Title */}
        <div className="mb-6">
          <FormProvider {...chartTypeFormProps}>
            <Label htmlFor="title" className="block text-sm font-medium mb-2">
              Title
            </Label>
            <Input
              id="title"
              placeholder="Add title"
              {...chartTypeFormProps.register('title', {
                required: 'Title is required',
              })}
            />
            <ErrorMessage
              errors={chartTypeFormProps.formState.errors}
              as={ErrorMessageText}
              name="title"
            />
          </FormProvider>
        </div>

        {/* Item Type Selection */}
        {chartFormStructure?.chart_types?.length > 0 && (
          <div className="mb-6">
            <Label className="text-xs font-medium text-muted-foreground">Item Type</Label>
            <FormProvider {...chartTypeFormProps}>
              <Controller
                name="itemType"
                control={chartTypeFormProps.control}
                rules={{ required: 'Item type is required' }}
                render={({ field }) => (
                  <div className="flex gap-1 mt-1">
                    {chartFormStructure.chart_types.map((type) => (
                      <button
                        key={type}
                        type="button"
                        onClick={() => field.onChange(type)}
                        className={cn(
                          'px-3 py-1.5 text-xs rounded-md border-2 transition-all',
                          field.value === type
                            ? 'bg-hover text-primary border-secondary font-medium'
                            : 'border-border hover:bg-hover',
                        )}
                      >
                        {type === DashboardItemType.GRAPH ? 'Graph' : 'Stat'}
                      </button>
                    ))}
                  </div>
                )}
              />
            </FormProvider>
          </div>
        )}

        {/* Chart Type Section */}
        {(itemType === DashboardItemType.GRAPH || itemType === DashboardItemType.STAT) && (
          <div className="mb-6">
            <div className="flex items-center mb-1">
              <Settings className="h-3 w-3 mr-1 text-muted-foreground" />
              <h3 className="text-xs font-medium">Chart Type</h3>
            </div>
            <FormProvider {...chartTypeFormProps}>
              <Controller
                name={itemType === DashboardItemType.GRAPH ? 'graphType' : 'metricType'}
                control={chartTypeFormProps.control}
                rules={{ required: 'Chart type is required' }}
                render={({ field }) => (
                  <div className="grid grid-cols-5 gap-1">
                    {(itemType === DashboardItemType.GRAPH
                      ? chartFormStructure?.graph_types
                      : chartFormStructure?.stat_types
                    )?.map((type) => {
                      const Icon = CHART_TYPE_TO_ICON[type];
                      return (
                        <button
                          key={type}
                          type="button"
                          onClick={() => field.onChange(type)}
                          className={cn(
                            'p-2 rounded-md border-2 transition-all flex flex-col items-center justify-center',
                            field.value === type
                              ? 'bg-hover text-primary border-secondary font-medium'
                              : 'border-border hover:bg-hover',
                          )}
                        >
                          {Icon && <Icon className="h-4 w-4 mb-1" />}
                          <span className="text-[10px]">
                            {LABEL_OVERRIDES[type] || type.charAt(0).toUpperCase() + type.slice(1)}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                )}
              />

              {/* Percentile Value Selection */}
              {itemType === DashboardItemType.STAT &&
                metricType === 'percentile' &&
                chartFormStructure?.percentiles?.length > 0 && (
                  <div className="mt-3">
                    <Label className="text-xs font-medium text-muted-foreground mb-1 block">
                      Percentile Value
                    </Label>
                    <Controller
                      name="percentileValue"
                      control={chartTypeFormProps.control}
                      rules={{
                        required: 'Percentile value is required when percentile is selected',
                      }}
                      render={({ field }) => (
                        <div className="flex gap-1">
                          {chartFormStructure.percentiles.map((percentile) => (
                            <button
                              key={percentile}
                              type="button"
                              onClick={() => field.onChange(percentile)}
                              className={cn(
                                'px-3 py-1.5 text-xs rounded-md border-2 transition-all',
                                field.value === percentile
                                  ? 'bg-hover text-primary border-secondary font-medium'
                                  : 'border-border hover:bg-hover',
                              )}
                            >
                              {percentile}
                            </button>
                          ))}
                        </div>
                      )}
                    />
                  </div>
                )}

              {/* Percentile Value Selection for LINE charts - only show for call_duration_percentile */}
              {itemType === DashboardItemType.GRAPH &&
                graphType === DashboardChart.LINE &&
                supportsPercentile &&
                chartFormStructure?.percentiles?.length > 0 && (
                  <div className="mt-3">
                    <Label className="text-xs font-medium text-muted-foreground mb-1 block">
                      Percentile (optional)
                    </Label>
                    <Controller
                      name="percentileValue"
                      control={chartTypeFormProps.control}
                      render={({ field }) => (
                        <div className="flex gap-1">
                          {chartFormStructure.percentiles.map((percentile) => (
                            <button
                              key={percentile}
                              type="button"
                              onClick={() =>
                                field.onChange(field.value === percentile ? undefined : percentile)
                              }
                              className={cn(
                                'px-3 py-1.5 text-xs rounded-md border-2 transition-all',
                                field.value === percentile
                                  ? 'bg-hover text-primary border-secondary font-medium'
                                  : 'border-border hover:bg-hover',
                              )}
                            >
                              {percentile.toUpperCase()}
                            </button>
                          ))}
                        </div>
                      )}
                    />
                  </div>
                )}
            </FormProvider>
          </div>
        )}

        {/* Dimension Size */}
        {itemType !== DashboardItemType.STAT && (
          <div className="mb-6">
            <div className="flex items-center mb-1">
              <Layout className="h-3 w-3 mr-1 text-muted-foreground" />
              <label className="text-xs font-medium">Dimension Size</label>
            </div>
            <FormProvider {...chartTypeFormProps}>
              <Controller
                name="dimensionSize"
                control={chartTypeFormProps.control}
                rules={{ required: 'Dimension size is required' }}
                render={({ field }) => (
                  <div className="flex gap-1">
                    {DimensionSizes.map((size) => (
                      <button
                        key={size}
                        type="button"
                        onClick={() => field.onChange(size)}
                        className={cn(
                          'px-3 py-1.5 text-xs rounded-md border-2 transition-all capitalize',
                          field.value === size
                            ? 'bg-hover text-primary border-secondary font-medium'
                            : 'border-border hover:bg-hover',
                        )}
                      >
                        {size}
                      </button>
                    ))}
                  </div>
                )}
              />
              {chartTypeFormProps.watch('dimensionSize') === DimensionSizes[3] && ( // "custom"
                <div className="flex space-x-2 mt-2">
                  <Controller
                    name="position.w"
                    control={chartTypeFormProps.control}
                    render={({ field }) => (
                      <div className="flex items-center space-x-1">
                        <Label htmlFor="customWidth" className="text-xs">
                          W:
                        </Label>
                        <Input
                          id="customWidth"
                          type="number"
                          className="w-16 h-7 text-xs"
                          {...field}
                          onChange={(e) => {
                            const value = parseInt(e.target.value, 10);
                            field.onChange(isNaN(value) ? undefined : value);
                          }}
                        />
                      </div>
                    )}
                  />
                  <Controller
                    name="position.h"
                    control={chartTypeFormProps.control}
                    render={({ field }) => (
                      <div className="flex items-center space-x-1">
                        <Label htmlFor="customHeight" className="text-xs">
                          H:
                        </Label>
                        <Input
                          id="customHeight"
                          type="number"
                          className="w-16 h-7 text-xs"
                          {...field}
                          onChange={(e) => {
                            const value = parseInt(e.target.value, 10);
                            field.onChange(isNaN(value) ? undefined : value);
                          }}
                        />
                      </div>
                    )}
                  />
                </div>
              )}
            </FormProvider>
          </div>
        )}

        {/* Only show Chart Configuration and filters when chartType is selected */}
        {chartType && typedConfig && (
          <FormProvider {...chartPropertiesFormProps}>
            {/* Chart Configuration Section - show for graphs and stats with primary fields */}
            {(itemType === DashboardItemType.GRAPH ||
              (itemType === DashboardItemType.STAT &&
                typedConfig.primary_field &&
                Object.keys(typedConfig.primary_field).length > 0)) && (
              <div className="mb-4 p-2.5 bg-muted/50 rounded-lg border border-border/70">
                <div className="flex items-center mb-2">
                  <BarChart className="h-3 w-3 mr-1 text-muted-foreground" />
                  <h3 className="text-xs font-medium">Chart Configuration</h3>
                </div>
                <div className="space-y-2">
                  <RenderChartBuilderFields
                    fieldData={typedConfig}
                    chartType={configKey as ChartType}
                    hideInternalHeaders={true}
                    hideFilters={true}
                    hideDisplayOptions={true}
                  />
                </div>
              </div>
            )}

            {/* Filters Section */}
            {typedConfig.chart_filters && Object.keys(typedConfig.chart_filters).length > 0 && (
              <div className="mb-4 p-3 bg-muted/50 rounded-lg border border-border/70">
                <div className="flex items-center mb-2">
                  <Filter className="h-3.5 w-3.5 mr-1.5 text-muted-foreground" />
                  <h3 className="text-xs font-medium">Filters</h3>
                </div>
                <RenderChartBuilderFields
                  fieldData={typedConfig}
                  chartType={configKey as ChartType}
                  hideInternalHeaders={true}
                  showOnlyFilters={true}
                />
              </div>
            )}

            {/* Display Options */}
            {(typedConfig.is_show_legend_toggle || chartType === DashboardChart.LINE) && (
              <div className="mb-4">
                <div className="flex items-center mb-1.5">
                  <Settings className="h-3.5 w-3.5 mr-1.5 text-muted-foreground" />
                  <h3 className="text-xs font-medium">Display Options</h3>
                </div>
                <div className="space-y-1.5">
                  {typedConfig.is_show_legend_toggle && (
                    <label className="flex items-center">
                      <Checkbox
                        id="is_show_legend"
                        checked={!!chartPropertiesFormProps.watch('is_show_legend')}
                        onCheckedChange={(checked) =>
                          chartPropertiesFormProps.setValue('is_show_legend', !!checked)
                        }
                        className="h-3.5 w-3.5"
                      />
                      <span className="ml-1.5 text-xs">Show Legend</span>
                    </label>
                  )}
                  {/* Percentage option for LINE charts */}
                  {chartType === DashboardChart.LINE && (
                    <label className="flex items-center">
                      <Checkbox
                        id="percentage-checkbox"
                        checked={!!chartTypeFormProps.watch('percentageValue')}
                        onCheckedChange={(checked) =>
                          chartTypeFormProps.setValue('percentageValue', checked === true)
                        }
                        className="h-3.5 w-3.5"
                      />
                      <span className="ml-1.5 text-xs">Show as percentage</span>
                    </label>
                  )}
                  {/* Temporarily disabled prior period option
                                    {chartType === DashboardChart.LINE && (
                                        <label className="flex items-center">
                                            <Checkbox
                                                id="is_show_prior_period"
                                                checked={!!chartPropertiesFormProps.watch("is_show_prior_period")}
                                                onCheckedChange={(checked) => chartPropertiesFormProps.setValue("is_show_prior_period", !!checked)}
                                                className="h-3.5 w-3.5"
                                            />
                                            <span className="ml-1.5 text-xs">Show Prior Period</span>
                                        </label>
                                    )} */}
                </div>
              </div>
            )}
          </FormProvider>
        )}
      </div>
    );
  }

  return (
    <Dialog
      open={isOpen}
      onOpenChange={(open) => {
        if (!open) handleClose();
      }}
    >
      <DialogContent className="w-[80vw] max-w-6xl h-[90vh] p-0 gap-0">
        <DialogHeader className="flex justify-between items-center px-6 py-4 border-b">
          <DialogTitle className="text-xl font-semibold">{dialogTitle}</DialogTitle>
        </DialogHeader>
        <div className="grid grid-cols-1 lg:grid-cols-2 overflow-hidden flex-1">
          <div className="p-6 border-r overflow-y-auto max-h-[calc(85vh-8rem)]">{content}</div>
          <div
            key={chartKey} // Force remount when chart type changes
            className={cn(
              'p-6 pt-4 bg-muted/5',
              chartType === DashboardChart.PIE ? 'overflow-visible' : 'overflow-y-auto',
              'max-h-[calc(85vh-8rem)]',
            )}
          >
            {(() => {
              // System health charts don't have preview
              if (metricType === 'system_health') {
                return (
                  <Card className="bg-background-secondary transition-all duration-100 border-none h-[250px] rounded-md flex flex-col justify-center items-center p-3">
                    <Text variant="body" className="text-center text-muted-foreground text-sm">
                      Preview not available for System Health charts
                    </Text>
                  </Card>
                );
              }

              // Check if preview data is stale (doesn't match current chart configuration)
              // Note: DashboardChart enum values are lowercase (e.g., "bar", "line", "pie", "total", "average")
              // For percentile charts, the backend now preserves the original chart type (p50, p90, p95)
              const isPercentileChart = metricType === 'percentile';
              const isPreviewStale =
                previewData?.chart &&
                chartBody &&
                // For graphs, check if the graph type matches
                ((itemType === DashboardItemType.GRAPH && previewData.chart.type !== chartType) ||
                  // For stats (non-percentile), check if the metric type matches
                  (itemType === DashboardItemType.STAT &&
                    !isPercentileChart &&
                    previewData.chart.type !== metricType) ||
                  // For percentile stats, check if the percentile value matches
                  (itemType === DashboardItemType.STAT &&
                    isPercentileChart &&
                    previewData.chart.type !== percentileValue) ||
                  // Check if switching between graph and stat (different chart categories)
                  (itemType === DashboardItemType.GRAPH &&
                    [
                      DashboardChart.PERCENTAGE,
                      DashboardChart.TOTAL,
                      DashboardChart.AVERAGE,
                      DashboardChart.P50,
                      DashboardChart.P90,
                      DashboardChart.P95,
                    ].includes(previewData.chart.type as DashboardChart)) ||
                  (itemType === DashboardItemType.STAT &&
                    !isPercentileChart &&
                    [
                      DashboardChart.BAR,
                      DashboardChart.LINE,
                      DashboardChart.PIE,
                      DashboardChart.COLUMN,
                      DashboardChart.DISTRIBUTION_TABLE,
                    ].includes(previewData.chart.type as DashboardChart)));

              // Loading state - show skeleton when:
              // 1. Preview is loading
              // 2. No chart type selected
              // 3. Preview data is stale (old chart type)
              if (isPreviewLoading || !effectiveChartType || isPreviewStale) {
                return (
                  <div
                    style={{
                      minHeight: '250px',
                      position: 'relative',
                    }}
                  >
                    <ChartSkeleton minHeight={250} className="h-full" />
                    {/* Add loading overlay with spinner for better visual feedback */}
                    <div className="absolute inset-0 flex flex-col items-center justify-center bg-background/50">
                      <Loader2 className="h-8 w-8 animate-spin text-muted-foreground mb-2" />
                      <Text variant="body" className="text-sm text-muted-foreground">
                        {isPreviewStale ? 'Updating preview...' : 'Loading preview...'}
                      </Text>
                    </div>
                  </div>
                );
              }

              // Check if we have valid preview data
              if (previewData?.chart && chartBody) {
                return (
                  <div
                    className="pointer-events-none w-full"
                    style={{
                      minHeight: chartType === DashboardChart.PIE ? '600px' : '250px',
                      height: chartType === DashboardChart.PIE ? '600px' : 'auto',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                    }}
                  >
                    <div className="w-full h-full">
                      {getChartComponent(
                        previewData.chart,
                        chartType === DashboardChart.PIE
                          ? 350
                          : getChartHeight({
                              h: chartBody.position?.h || 3,
                            }),
                      )}
                    </div>
                  </div>
                );
              }

              // No preview available yet
              return (
                <Card className="bg-background-secondary transition-all duration-100 border-none h-[250px] rounded-md flex flex-col justify-center items-center p-3">
                  <Text variant="body" className="text-muted-foreground text-sm">
                    Complete the required fields for a preview
                  </Text>
                </Card>
              );
            })()}
          </div>
        </div>
        <DialogFooter className="flex justify-between items-center px-6 py-4 border-t">
          {isEditMode && (
            <Button type="button" variant="destructive" onClick={handleDelete} className="mr-auto">
              Delete Item
            </Button>
          )}
          <div className="flex space-x-3">
            <Button type="button" variant="outline" onClick={handleClose}>
              Cancel
            </Button>
            <Button type="button" onClick={handleSubmit} disabled={!isFormValid || isSubmitting}>
              {submitButtonLabel}
            </Button>
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default CreateDashboardItemDialog;
