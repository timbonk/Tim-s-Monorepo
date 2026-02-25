import React from 'react';
import { Controller, useFormContext } from 'react-hook-form';
import { ErrorMessage } from '@hookform/error-message';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import SelectionGroup from '../SelectionGroup';
import PercentileButtonGroup from '../PercentileButtonGroup';
import ErrorMessageText from '../ErrorMessageText';
import {
  DashboardItemFormData,
  ChartFormData,
  ChartType,
  DimensionSizes,
  DashboardItemType,
} from '../types';
import { DashboardChart } from '@/app/utils/charts';

interface RenderChartTypeFieldsProps {
  chartFormData: ChartFormData;
  chartType: ChartType;
}

const RenderChartTypeFields: React.FC<RenderChartTypeFieldsProps> = ({
  chartFormData,
  chartType,
}) => {
  const chartTypeFormProps = useFormContext<DashboardItemFormData>();
  const itemType = chartTypeFormProps.watch('itemType');
  const metricType = chartTypeFormProps.watch('metricType');
  const graphType = chartTypeFormProps.watch('graphType');

  return (
    <form className="mt-2 space-y-4">
      <div className="space-y-2">
        <div className="grid grid-cols-1 gap-x-6 gap-y-4 px-2">
          <SelectionGroup
            label="Item Type"
            name="itemType"
            options={chartFormData.chart_types}
            rules={{ required: 'Item type is required' }}
          />

          {itemType === DashboardItemType.GRAPH && (
            <SelectionGroup
              label="Graph Type"
              name="graphType"
              options={chartFormData.graph_types}
              rules={{ required: 'Graph type is required' }}
            />
          )}

          {itemType === DashboardItemType.STAT && (
            <SelectionGroup
              label="Metric Type"
              name="metricType"
              options={chartFormData.stat_types}
              rules={{ required: 'Metric type is required' }}
            />
          )}

          {itemType === DashboardItemType.STAT && metricType === 'percentile' && (
            <PercentileButtonGroup
              label="Percentile Value"
              name="percentileValue"
              options={chartFormData.percentiles}
              rules={{ required: 'Percentile value is required' }}
            />
          )}

          {itemType !== DashboardItemType.STAT && (
            <div className="flex space-x-4 items-end">
              <SelectionGroup
                label="Dimension Size"
                name="dimensionSize"
                options={[...DimensionSizes]}
                rules={{ required: 'Dimension size is required' }}
              />
            </div>
          )}
          {chartTypeFormProps.watch('dimensionSize') === DimensionSizes[3] && ( // "custom"
            <div className="flex space-x-4">
              <Controller
                name="position.w"
                control={chartTypeFormProps.control}
                defaultValue={chartTypeFormProps.getValues('position.w')}
                render={({ field, fieldState }) => (
                  <div>
                    <Label htmlFor="customWidth">Width</Label>
                    <Input
                      id="customWidth"
                      type="number"
                      placeholder="Enter width"
                      className="w-[8rem]"
                      {...field}
                      onChange={(e: React.ChangeEvent<HTMLInputElement>) => {
                        const value = parseInt(e.target.value, 10);
                        field.onChange(isNaN(value) ? undefined : value);
                      }}
                    />
                    <ErrorMessage
                      errors={chartTypeFormProps.formState.errors}
                      as={ErrorMessageText}
                      name="position.w"
                    />
                  </div>
                )}
              />
              <Controller
                name="position.h"
                control={chartTypeFormProps.control}
                defaultValue={chartTypeFormProps.getValues('position.h')}
                render={({ field, fieldState }) => (
                  <div>
                    <Label htmlFor="customHeight">Height</Label>
                    <Input
                      id="customHeight"
                      type="number"
                      className="w-[8rem]"
                      placeholder="Enter height"
                      {...field}
                      onChange={(e: React.ChangeEvent<HTMLInputElement>) => {
                        const value = parseInt(e.target.value, 10);
                        field.onChange(isNaN(value) ? undefined : value);
                      }}
                    />
                    <ErrorMessage
                      errors={chartTypeFormProps.formState.errors}
                      as={ErrorMessageText}
                      name="position.h"
                    />
                  </div>
                )}
              />
            </div>
          )}
          <div>
            <Label>Title</Label>
            <div className="mt-4">
              <Input
                id="title"
                placeholder="Add title"
                className="text-primary"
                {...chartTypeFormProps.register('title', {
                  required: 'Title is required',
                })}
              />
              <ErrorMessage
                errors={chartTypeFormProps.formState.errors}
                as={ErrorMessageText}
                name="title"
              />
            </div>
          </div>
        </div>
      </div>
    </form>
  );
};

export default RenderChartTypeFields;
