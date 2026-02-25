import React from 'react';
import { Controller, RegisterOptions, useFormContext } from 'react-hook-form';
import { Label } from '@/components/ui/label';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import PercentileButton from '../PercentileButton';
import { DashboardItemFormData, SelectionOption } from '../types';
import { CHART_TYPE_TO_ICON } from '../constants';

export interface PercentileButtonGroupProps {
  name: keyof DashboardItemFormData;
  options: string[];
  rules?: RegisterOptions<DashboardItemFormData, keyof DashboardItemFormData>;
  label?: string;
}

const PercentileButtonGroup: React.FC<PercentileButtonGroupProps> = ({
  options,
  name,
  rules,
  label,
}) => {
  const {
    control,
    formState: { errors },
  } = useFormContext<DashboardItemFormData>();

  const selectOptions: SelectionOption[] = React.useMemo(
    () =>
      options.map((opt) => ({
        value: opt,
        label: stringToSentenceCase(opt),
        icon: CHART_TYPE_TO_ICON[opt], // This will use the shared constant
      })),
    [options],
  );
  return (
    <div>
      {label && <Label>{label}</Label>}
      <Controller
        name={name}
        control={control}
        rules={rules}
        render={({ field }) => (
          <div className="space-x-2 mt-4 ">
            {selectOptions.map((opt) => (
              <PercentileButton
                key={opt.value}
                label={opt.label}
                isSelected={field.value === opt.value}
                onClick={() => field.onChange(opt.value)}
              />
            ))}
          </div>
        )}
      />
      {errors[name]?.message && <p className="text-sm text-red-500 mt-1">{errors[name].message}</p>}
    </div>
  );
};

export default PercentileButtonGroup;
