import React, { useEffect } from 'react';
import { Controller, useFormContext } from 'react-hook-form';
import { ErrorMessage } from '@hookform/error-message';
import { Checkbox } from '@/components/ui/checkbox';
import { Label } from '@/components/ui/label';
import { StackedInputs } from '@/components/inputs/StackedInputs';
import ErrorMessageText from '../ErrorMessageText';
import {
  ChartBuilderState,
  ChartConfigValue,
  GraphChartDetailConfig,
  StatChartDetailConfig,
  ChartType,
  GraphType, // Import for casting
  StatType, // Import for casting
} from '../types';
import { DashboardChart } from '@/app/utils/charts';
import { DEFAULT_FIELD_VALUE } from '../constants';
import { CHART_TYPE_LABEL_MAP } from './constants';

interface RenderChartBuilderFieldsProps {
  fieldData: GraphChartDetailConfig | StatChartDetailConfig;
  chartType: ChartType;
  hideInternalHeaders?: boolean;
  showOnlyFilters?: boolean;
  hideFilters?: boolean;
  hideDisplayOptions?: boolean;
}

// Utility function to get all currently used fields
const getUsedFields = (
  primaryField: ChartConfigValue | undefined,
  secondaryField: ChartConfigValue | undefined,
  additionalFilters: ChartConfigValue[] | undefined,
): string[] => {
  const usedFields: string[] = [];

  if (primaryField?.primaryValue) {
    usedFields.push(primaryField.primaryValue);
  }

  if (secondaryField?.primaryValue) {
    usedFields.push(secondaryField.primaryValue);
  }

  if (additionalFilters) {
    additionalFilters.forEach((filter) => {
      if (filter.primaryValue) {
        usedFields.push(filter.primaryValue);
      }
    });
  }

  return usedFields;
};

// Utility function to filter out used fields from options
const filterUsedFields = (
  options: { value: string; label: string }[],
  usedFields: string[],
): { value: string; label: string }[] => {
  return options.filter((option) => !usedFields.includes(option.value));
};

const RenderChartBuilderFields: React.FC<RenderChartBuilderFieldsProps> = ({
  fieldData,
  chartType,
  hideInternalHeaders = false,
  showOnlyFilters = false,
  hideFilters = false,
  hideDisplayOptions = false,
}) => {
  const chartBuilderForm = useFormContext<ChartBuilderState>();
  const primaryField = chartBuilderForm.watch('primaryField');
  const secondaryField = chartBuilderForm.watch('secondaryField');
  const primaryFieldKey = chartBuilderForm.watch('primaryField.primaryValue');
  const additionalFilters = chartBuilderForm.watch('additionalFilters');

  // Cast chartType for indexing CHART_TYPE_LABEL_MAP
  const displayChartType = chartType as GraphType | StatType;

  // Get all currently used fields
  const usedFields = getUsedFields(primaryField, secondaryField, additionalFilters);

  // Handle field availability changes when switching chart types
  useEffect(() => {
    const availablePrimaryFields = Object.keys(fieldData?.primary_field || {});

    // If primary field is set but not available in new chart type, clear it
    if (primaryField?.primaryValue && !availablePrimaryFields.includes(primaryField.primaryValue)) {
      chartBuilderForm.setValue('primaryField', DEFAULT_FIELD_VALUE);
    }

    // If secondary field is set but not available in new chart type, clear it
    if (secondaryField?.primaryValue) {
      const availableSecondaryFields = Object.keys(fieldData?.secondary_field || {});
      if (
        !availableSecondaryFields.includes(secondaryField.primaryValue) &&
        !availableSecondaryFields.includes('all')
      ) {
        chartBuilderForm.setValue('secondaryField', DEFAULT_FIELD_VALUE);
      }
    }

    // If filter fields are set but not available in new chart type, clear them
    if (additionalFilters) {
      const availableFilterFields = Object.keys(fieldData?.chart_filters || {});
      const updatedFilters = additionalFilters.map((filter) => {
        if (filter.primaryValue && !availableFilterFields.includes(filter.primaryValue)) {
          return DEFAULT_FIELD_VALUE;
        }
        return filter;
      });

      if (JSON.stringify(updatedFilters) !== JSON.stringify(additionalFilters)) {
        chartBuilderForm.setValue('additionalFilters', updatedFilters);
      }
    }
  }, [
    chartType,
    fieldData,
    primaryField?.primaryValue,
    secondaryField?.primaryValue,
    additionalFilters,
    chartBuilderForm,
  ]);

  // Handle clearing fields when they become unavailable due to being used elsewhere
  useEffect(() => {
    // Clear primary field if it's now used elsewhere
    if (primaryField?.primaryValue) {
      const otherUsedFields = usedFields.filter((field) => field !== primaryField.primaryValue);
      if (otherUsedFields.includes(primaryField.primaryValue)) {
        chartBuilderForm.setValue('primaryField', DEFAULT_FIELD_VALUE);
      }
    }

    // Clear secondary field if it's now used elsewhere
    if (secondaryField?.primaryValue) {
      const otherUsedFields = usedFields.filter((field) => field !== secondaryField.primaryValue);
      if (otherUsedFields.includes(secondaryField.primaryValue)) {
        chartBuilderForm.setValue('secondaryField', DEFAULT_FIELD_VALUE);
      }
    }

    // Clear filter fields if they're now used elsewhere
    if (additionalFilters) {
      const updatedFilters = additionalFilters.map((filter) => {
        if (filter.primaryValue) {
          const otherUsedFields = usedFields.filter((field) => field !== filter.primaryValue);
          if (otherUsedFields.includes(filter.primaryValue)) {
            return DEFAULT_FIELD_VALUE;
          }
        }
        return filter;
      });

      if (JSON.stringify(updatedFilters) !== JSON.stringify(additionalFilters)) {
        chartBuilderForm.setValue('additionalFilters', updatedFilters);
      }
    }
  }, [
    usedFields,
    primaryField?.primaryValue,
    secondaryField?.primaryValue,
    additionalFilters,
    chartBuilderForm,
  ]);

  const primaryFieldValues = React.useMemo(() => {
    return fieldData?.primary_field &&
      primaryField?.primaryValue &&
      fieldData.primary_field[primaryField.primaryValue]
      ? fieldData.primary_field[primaryField.primaryValue]
      : [];
  }, [fieldData?.primary_field, primaryField]);

  const secondaryFieldFields = React.useMemo(() => {
    if (fieldData?.secondary_field && Object.keys(fieldData.secondary_field).length > 0) {
      const secondaryConfig = fieldData.secondary_field as any;
      let currentSecondarySource: Record<string, string[]> | undefined;
      if (primaryFieldKey && secondaryConfig[primaryFieldKey]) {
        currentSecondarySource = secondaryConfig[primaryFieldKey];
      } else if (secondaryConfig['all']) {
        currentSecondarySource = secondaryConfig['all'];
      }
      if (currentSecondarySource) {
        return Object.keys(currentSecondarySource);
      }
    }
    return [];
  }, [fieldData?.secondary_field, primaryFieldKey]);

  const secondaryFieldValues = React.useMemo(() => {
    if (fieldData?.secondary_field && secondaryField?.primaryValue) {
      const secondaryConfig = fieldData.secondary_field as any;
      let currentSecondarySource: Record<string, string[]> | undefined;
      if (secondaryField.primaryValue && secondaryConfig[secondaryField.primaryValue]) {
        currentSecondarySource = secondaryConfig[secondaryField.primaryValue];
      } else if (secondaryConfig['all']) {
        currentSecondarySource = secondaryConfig['all'];
      }
      if (currentSecondarySource && currentSecondarySource[secondaryField?.primaryValue]) {
        return currentSecondarySource[secondaryField?.primaryValue];
      }
    }
    return [];
  }, [fieldData?.secondary_field, secondaryField]);

  const chartFilterKeys = React.useMemo(() => {
    if (fieldData.chart_filters && typeof fieldData.chart_filters === 'object') {
      return Object.keys(fieldData.chart_filters);
    }
    return [];
  }, [fieldData.chart_filters]);

  const chartFilterValues: string[][] = React.useMemo(() => {
    if (additionalFilters?.length) {
      return additionalFilters.map((filter: ChartConfigValue) => {
        const filterKey = filter.primaryValue;

        // Check if it's a chart filter (this should be the primary source for all filters)
        if (
          fieldData.chart_filters &&
          typeof fieldData.chart_filters === 'object' &&
          fieldData.chart_filters[filterKey]
        ) {
          return fieldData.chart_filters[filterKey];
        }

        // Check if it's a primary field (fallback for stats that might have primary fields)
        if (
          fieldData.primary_field &&
          typeof fieldData.primary_field === 'object' &&
          fieldData.primary_field[filterKey]
        ) {
          // For average stat, don't use duration_seconds as a filter
          if (chartType === DashboardChart.AVERAGE && filterKey === 'duration_seconds') {
            return [];
          }
          return fieldData.primary_field[filterKey];
        }

        return [];
      });
    }
    return [];
  }, [fieldData.chart_filters, fieldData.primary_field, additionalFilters, chartType]);

  const isOnlyPrimaryField = Object.keys(fieldData.primary_field || {}).length === 1;

  // Business logic to set initial primary field value if only one primary field exists
  useEffect(() => {
    if (isOnlyPrimaryField && !primaryField?.primaryValue) {
      chartBuilderForm.setValue('primaryField', {
        primaryValue: Object.keys(fieldData.primary_field || {})[0],
        secondaryValue: '',
      });
    }
  }, [isOnlyPrimaryField, fieldData.primary_field, chartBuilderForm]); // Removed chartType dependency to avoid overriding preserved fields

  // Filter options to exclude already used fields
  const availablePrimaryFieldOptions = React.useMemo(() => {
    const allOptions = Object.keys(fieldData.primary_field || {}).map((key) => ({
      value: key,
      label: key,
    }));
    // Don't filter out the current primary field from its own options
    const otherUsedFields = usedFields.filter((field) => field !== primaryField?.primaryValue);
    return filterUsedFields(allOptions, otherUsedFields);
  }, [fieldData.primary_field, usedFields, primaryField?.primaryValue]);

  const availableSecondaryFieldOptions = React.useMemo(() => {
    const allOptions = secondaryFieldFields.map((key) => ({ value: key, label: key }));
    // Don't filter out the current secondary field from its own options
    const otherUsedFields = usedFields.filter((field) => field !== secondaryField?.primaryValue);
    return filterUsedFields(allOptions, otherUsedFields);
  }, [secondaryFieldFields, usedFields, secondaryField?.primaryValue]);

  const availableFilterOptions = React.useMemo(() => {
    // For stats, include primary field options in filter options, but exclude the actual primary field
    const allOptions = [...chartFilterKeys];

    // If this is a stat chart, also include primary field options, but exclude the primary field itself
    if (
      chartType === DashboardChart.AVERAGE ||
      chartType === DashboardChart.TOTAL ||
      chartType === DashboardChart.PERCENTAGE
    ) {
      const primaryFieldKeys = Object.keys(fieldData.primary_field || {});
      // For average stat, exclude duration_seconds from filter options since it's the primary field
      if (chartType === DashboardChart.AVERAGE) {
        const filterPrimaryFields = primaryFieldKeys.filter(
          (key) => !['duration_seconds', 'average_latency', 'p95_latency'].includes(key),
        );
        allOptions.push(...filterPrimaryFields);
      } else {
        allOptions.push(...primaryFieldKeys);
      }
    }

    const allOptionsWithLabels = allOptions.map((key) => ({ value: key, label: key }));

    // Don't filter out any currently selected filter fields from their own options
    const otherUsedFields = usedFields.filter((field) => {
      // Keep the field if it's currently selected in any filter
      return !additionalFilters?.some((filter) => filter.primaryValue === field);
    });
    return filterUsedFields(allOptionsWithLabels, otherUsedFields);
  }, [chartFilterKeys, usedFields, additionalFilters, chartType, fieldData.primary_field]);

  return (
    <form className="mt-4 space-y-4 px-2">
      <div className="flex flex-col space-y-4">
        {Boolean(fieldData?.metric_types?.length) && !showOnlyFilters && (
          <Controller
            name="metricTypes"
            control={chartBuilderForm.control}
            defaultValue={[]}
            render={({ field: controllerField }) => (
              <div>
                <StackedInputs
                  items={controllerField?.value || []}
                  hideAddButton={
                    // Hide add button when we have 2 metrics (maximum allowed)
                    (controllerField.value?.length || 0) >= 2
                  }
                  primaryLabel="Metrics"
                  primaryPlaceholder="Select metric"
                  primaryInputType="select"
                  secondaryInputType="none"
                  isRemoveActiveSelectOptions
                  primarySelectOptions={fieldData.metric_types?.map((key) => ({
                    value: key,
                    label: key,
                  }))}
                  onItemChange={(index: number, changedInputKey, value: string | number) => {
                    const newMetrics = [...(controllerField.value || [])];
                    newMetrics[index] = {
                      primaryValue: String(value),
                    };
                    controllerField.onChange(newMetrics);
                  }}
                  onItemRemove={(index: number) => {
                    const currentFilters = controllerField.value || [];
                    const newFilters =
                      (controllerField.value?.length || 0) > 1
                        ? currentFilters.filter((_, i) => i !== index)
                        : [DEFAULT_FIELD_VALUE];
                    controllerField.onChange(newFilters);
                  }}
                  onItemAdd={() => {
                    // Only allow adding if we have less than 2 metrics
                    const currentLength = controllerField.value?.length || 0;
                    if (currentLength < 2) {
                      const newMetrics = [...(controllerField.value || [])];
                      newMetrics.push(DEFAULT_FIELD_VALUE);
                      controllerField.onChange(newMetrics);
                    }
                  }}
                />
                <ErrorMessage
                  errors={chartBuilderForm.formState.errors}
                  as={ErrorMessageText}
                  name="metricTypes"
                />
              </div>
            )}
          />
        )}

        {/* Chart Configuration Section Divider */}
        {!hideInternalHeaders &&
          (Boolean(Object.values(fieldData?.primary_field || {}).length) ||
            Boolean(secondaryFieldFields.length) ||
            chartFilterKeys.length > 0) && (
            <div className="border-t border-gray-200 pt-4 mt-4">
              <h3 className="text-base font-semibold text-primary mb-4">Chart Configuration</h3>
            </div>
          )}
        {Boolean(Object.values(fieldData?.primary_field || {}).length) && !showOnlyFilters && (
          <div>
            <Controller
              name="primaryField"
              control={chartBuilderForm.control}
              defaultValue={DEFAULT_FIELD_VALUE}
              rules={{
                validate: ({ primaryValue }: ChartConfigValue) => {
                  // Skip validation for average charts since primary field is hidden
                  // Skip validation for line charts and distribution tables since primary field should not have values
                  if (
                    chartType === DashboardChart.AVERAGE ||
                    chartType === DashboardChart.LINE ||
                    chartType === DashboardChart.DISTRIBUTION_TABLE
                  )
                    return true;

                  // Only validate if the field is actually required for this chart type
                  const hasPrimaryFields =
                    fieldData?.primary_field && Object.keys(fieldData.primary_field).length > 0;
                  if (hasPrimaryFields && !primaryValue) return 'Field is required';

                  return true;
                },
              }}
              render={({ field: controllerField }) => (
                <StackedInputs
                  items={[
                    (controllerField.value.primaryValue && controllerField.value) ||
                      DEFAULT_FIELD_VALUE,
                  ]}
                  primaryInputType="select"
                  secondaryWidth="flex-1"
                  primaryLabel={
                    CHART_TYPE_LABEL_MAP[displayChartType]?.first?.primaryLabel || 'Key'
                  }
                  primaryPlaceholder={
                    CHART_TYPE_LABEL_MAP[displayChartType]?.first?.primaryPlaceholder ||
                    'Select key'
                  }
                  secondaryLabel={
                    CHART_TYPE_LABEL_MAP[displayChartType]?.first?.secondaryLabel || 'Value'
                  }
                  secondaryPlaceholder={
                    CHART_TYPE_LABEL_MAP[displayChartType]?.first?.secondaryPlaceholder ||
                    'Select value'
                  }
                  secondaryInputType={
                    chartType === DashboardChart.BAR ||
                    chartType === DashboardChart.PIE ||
                    chartType === DashboardChart.DISTRIBUTION_TABLE ||
                    chartType === DashboardChart.AVERAGE ||
                    chartType === DashboardChart.LINE
                      ? 'none'
                      : primaryFieldValues.length > 0
                        ? 'select'
                        : 'none'
                  }
                  hideRemoveButton={isOnlyPrimaryField}
                  disablePrimaryInput={isOnlyPrimaryField}
                  primarySelectOptions={availablePrimaryFieldOptions}
                  secondarySelectOptions={primaryFieldValues.map((key) => ({
                    value: key,
                    label: key,
                  }))}
                  onItemChange={(index: number, changedInputKey, value: string | number) => {
                    if (changedInputKey === 'primaryValue') {
                      controllerField.onChange({
                        primaryValue: String(value),
                        secondaryValue: '',
                      });
                    } else if (changedInputKey === 'secondaryValue') {
                      controllerField.onChange({
                        ...(controllerField.value || {
                          primaryValue: '',
                        }),
                        secondaryValue: String(value),
                      });
                    }
                  }}
                  onItemRemove={() => {
                    controllerField.onChange(DEFAULT_FIELD_VALUE);
                  }}
                />
              )}
            />
            <ErrorMessage
              errors={chartBuilderForm.formState.errors}
              as={ErrorMessageText}
              name="primaryField"
            />
          </div>
        )}
        {Boolean(secondaryFieldFields.length) && !showOnlyFilters && (
          <Controller
            name="secondaryField"
            control={chartBuilderForm.control}
            defaultValue={DEFAULT_FIELD_VALUE}
            render={({ field: controllerField }) => (
              <div>
                <StackedInputs
                  items={[controllerField.value || DEFAULT_FIELD_VALUE]}
                  primaryLabel={
                    CHART_TYPE_LABEL_MAP[displayChartType]?.second?.primaryLabel || 'Key'
                  }
                  primaryPlaceholder={
                    CHART_TYPE_LABEL_MAP[displayChartType]?.second?.primaryPlaceholder ||
                    'Select key'
                  }
                  secondaryLabel={
                    CHART_TYPE_LABEL_MAP[displayChartType]?.second?.secondaryLabel || 'Value'
                  }
                  secondaryPlaceholder={
                    CHART_TYPE_LABEL_MAP[displayChartType]?.second?.secondaryPlaceholder ||
                    'Select value'
                  }
                  primaryInputType="select"
                  secondaryWidth="flex-1"
                  secondaryInputType={
                    chartType === DashboardChart.BAR ||
                    chartType === DashboardChart.PIE ||
                    chartType === DashboardChart.COLUMN ||
                    chartType === DashboardChart.LINE ||
                    chartType === DashboardChart.DISTRIBUTION_TABLE
                      ? 'none'
                      : secondaryFieldValues.length > 0
                        ? 'select'
                        : 'none'
                  }
                  primarySelectOptions={availableSecondaryFieldOptions}
                  secondarySelectOptions={secondaryFieldValues.map((key) => ({
                    value: key,
                    label: key,
                  }))}
                  onItemChange={(index: number, changedInputKey, value: string | number) => {
                    if (changedInputKey === 'primaryValue') {
                      controllerField.onChange({
                        primaryValue: String(value),
                        secondaryValue: '',
                      });
                    } else if (changedInputKey === 'secondaryValue') {
                      controllerField.onChange({
                        ...(controllerField.value || {
                          primaryValue: '',
                        }),
                        secondaryValue: String(value),
                      });
                    }
                  }}
                  onItemRemove={() => {
                    controllerField.onChange(DEFAULT_FIELD_VALUE);
                  }}
                />
                {/* NEW: Nested Group By for column charts with repeat_session */}
                {chartType === DashboardChart.COLUMN &&
                  chartBuilderForm.watch('secondaryField')?.primaryValue === 'repeat_session' && (
                    <Controller
                      name="nestedGroupBy"
                      control={chartBuilderForm.control}
                      defaultValue={''}
                      render={({ field }) => (
                        <div className="mt-2">
                          <Label className="text-xs font-medium text-muted-foreground mb-1 block">
                            Second Group By
                          </Label>
                          <StackedInputs
                            items={[
                              {
                                primaryValue: field.value || '',
                                secondaryValue: '',
                              },
                            ]}
                            primaryLabel=""
                            primaryPlaceholder="Select field"
                            secondaryLabel=""
                            secondaryPlaceholder=""
                            primaryInputType="select"
                            secondaryInputType="none"
                            primarySelectOptions={secondaryFieldFields
                              .filter((f) => f !== 'repeat_session')
                              .map((key) => ({
                                value: key,
                                label: key,
                              }))}
                            onItemChange={(
                              index: number,
                              changedInputKey,
                              value: string | number,
                            ) => {
                              if (changedInputKey === 'primaryValue') {
                                field.onChange(String(value));
                              }
                            }}
                            onItemRemove={() => {
                              field.onChange('');
                            }}
                          />
                        </div>
                      )}
                    />
                  )}
                <ErrorMessage
                  errors={chartBuilderForm.formState.errors}
                  as={ErrorMessageText}
                  name="secondaryField"
                />
              </div>
            )}
          />
        )}
        {chartFilterKeys.length > 0 && !hideFilters && (
          <Controller
            name="additionalFilters"
            control={chartBuilderForm.control}
            defaultValue={[]}
            rules={{
              validate: (values: ChartConfigValue[] | undefined) => {
                if (!values || values.length === 0) return true;
                for (let i = 0; i < values.length; i++) {
                  const item = values[i];
                  if (item.primaryValue && !item.secondaryValue) {
                    // Check if there are actually values available for this filter
                    const filterValues = fieldData.chart_filters?.[item.primaryValue];
                    if (filterValues && filterValues.length > 0) {
                      return 'Value is required if a field is selected';
                    }
                    // If no values available, it's okay to have no secondary value
                  }
                }
                return true;
              },
            }}
            render={({ field: controllerField }) => (
              <div>
                <StackedInputs
                  items={controllerField.value || []}
                  primaryLabel={
                    CHART_TYPE_LABEL_MAP[displayChartType]?.third?.primaryLabel || 'Key'
                  }
                  primaryPlaceholder={
                    CHART_TYPE_LABEL_MAP[displayChartType]?.third?.primaryPlaceholder ||
                    'Select key'
                  }
                  secondaryLabel={
                    CHART_TYPE_LABEL_MAP[displayChartType]?.third?.secondaryLabel || 'Value'
                  }
                  secondaryPlaceholder={
                    CHART_TYPE_LABEL_MAP[displayChartType]?.third?.secondaryPlaceholder ||
                    'Select value'
                  }
                  primaryInputType="select"
                  secondaryWidth="flex-1"
                  secondaryInputType={chartFilterKeys.length > 0 ? 'select' : 'none'}
                  primarySelectOptions={availableFilterOptions}
                  secondarySelectOptions={chartFilterValues.map((values) =>
                    values.map((value) => ({
                      value,
                      label: value,
                    })),
                  )}
                  rowPadding="py-4"
                  onItemChange={(index: number, changedInputKey, value: string | number) => {
                    const currentFilters = controllerField.value || [];
                    const newFilters = [...currentFilters];
                    if (newFilters[index]) {
                      const updatedItem = { ...newFilters[index] };
                      if (changedInputKey === 'primaryValue') {
                        updatedItem.primaryValue = String(value);
                        updatedItem.secondaryValue = '';
                      } else if (changedInputKey === 'secondaryValue') {
                        updatedItem.secondaryValue = String(value);
                      }
                      newFilters[index] = updatedItem;
                      controllerField.onChange(newFilters);
                    }
                  }}
                  onItemRemove={(index: number) => {
                    const currentFilters = controllerField.value || [];
                    const newFilters =
                      (controllerField.value?.length || 0) > 1
                        ? currentFilters.filter((_, i) => i !== index)
                        : [DEFAULT_FIELD_VALUE];
                    controllerField.onChange(newFilters);
                  }}
                  onItemAdd={() => {
                    const currentFilters = controllerField.value || [];

                    // Check if all current filters have both field and value filled
                    const allFiltersComplete = currentFilters.every(
                      (filter) =>
                        filter.primaryValue &&
                        filter.primaryValue.trim() !== '' &&
                        filter.secondaryValue &&
                        filter.secondaryValue.trim() !== '',
                    );

                    // Only add new filter if all current filters are complete
                    if (allFiltersComplete) {
                      const newFilters = [...currentFilters, DEFAULT_FIELD_VALUE];
                      controllerField.onChange(newFilters);
                    }
                  }}
                  disableAddButton={(() => {
                    const currentFilters = controllerField.value || [];
                    return !currentFilters.every(
                      (filter) =>
                        filter.primaryValue &&
                        filter.primaryValue.trim() !== '' &&
                        filter.secondaryValue &&
                        filter.secondaryValue.trim() !== '',
                    );
                  })()}
                />
                <ErrorMessage
                  errors={chartBuilderForm.formState.errors}
                  as={ErrorMessageText}
                  name="additionalFilters"
                />
              </div>
            )}
          />
        )}
        <div className="col-span-full grid grid-cols-2 gap-4 mt-4">
          {fieldData.is_show_legend_toggle && !hideDisplayOptions && !showOnlyFilters && (
            <div className="flex items-center space-x-2">
              <Controller
                name="is_show_legend"
                control={chartBuilderForm.control}
                defaultValue={false}
                render={({ field }) => (
                  <Checkbox
                    id="is_show_legend"
                    checked={!!field.value}
                    onCheckedChange={field.onChange}
                  />
                )}
              />
              <Label htmlFor="is_show_legend" className="cursor-pointer">
                Show Legend
              </Label>
            </div>
          )}
          {/* Hide prior period option for now
                    {fieldData.is_show_prior_period_toggle && (
                        <div className="flex items-center space-x-2">
                            <Controller
                                name="is_show_prior_period"
                                control={chartBuilderForm.control}
                                defaultValue={false}
                                render={({ field }) => (
                                    <Checkbox
                                        id="is_show_prior_period"
                                        checked={!!field.value}
                                        onCheckedChange={field.onChange}
                                    />
                                )}
                            />
                            <Label htmlFor="is_show_prior_period" className="cursor-pointer">
                                Show Prior Period
                            </Label>
                        </div>
                    )}
                    */}
        </div>
      </div>
    </form>
  );
};

export default RenderChartBuilderFields;
