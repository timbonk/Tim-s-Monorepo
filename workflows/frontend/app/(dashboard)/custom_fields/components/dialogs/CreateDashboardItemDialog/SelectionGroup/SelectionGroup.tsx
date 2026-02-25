import React from 'react';
import { Controller, RegisterOptions, useFormContext } from 'react-hook-form';
import { Label } from '@/components/ui/label';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import SelectionBoxOption from '../SelectionBoxOption';
import { DashboardItemFormData, SelectionOption } from '../types'; // Corrected path
import { CHART_TYPE_TO_ICON } from '../constants'; // Corrected path

export interface SelectionGroupProps {
  options: string[];
  name: keyof DashboardItemFormData;
  rules?: RegisterOptions<DashboardItemFormData, keyof DashboardItemFormData>;
  label?: string;
}

export const LABEL_OVERRIDES: Record<string, string> = {
  distribution_table: 'Distribution',
};

const SelectionGroup: React.FC<SelectionGroupProps> = ({ name, options, rules, label }) => {
  const {
    control,
    formState: { errors },
  } = useFormContext<DashboardItemFormData>();

  const selectOptions: SelectionOption[] = React.useMemo(
    () =>
      options.map((opt) => ({
        value: opt,
        label: LABEL_OVERRIDES[opt] || stringToSentenceCase(opt),
        icon: CHART_TYPE_TO_ICON[opt],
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
          <div className="flex flex-wrap justify-start gap-4 mt-4">
            {selectOptions.map((opt) => (
              <SelectionBoxOption
                key={opt.value}
                icon={opt.icon}
                label={opt.label}
                value={opt.value}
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

export default SelectionGroup;
