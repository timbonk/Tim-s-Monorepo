import { ComponentProps } from 'react';
import { StackedInputs } from '@/components/inputs/StackedInputs';
import { GraphType, StatType } from '../types';

export type PropsForChartType = Pick<
  ComponentProps<typeof StackedInputs>,
  'primaryLabel' | 'primaryPlaceholder'
> & {
  secondaryLabel?: ComponentProps<typeof StackedInputs>['secondaryLabel'];
  secondaryPlaceholder?: ComponentProps<typeof StackedInputs>['secondaryPlaceholder'];
};

export type FormFieldLabels = {
  first?: PropsForChartType;
  second?: PropsForChartType;
  third?: PropsForChartType;
};

// This map is specifically for GraphType or StatType, not Percentile values directly
export const CHART_TYPE_LABEL_MAP: Partial<Record<GraphType | StatType, FormFieldLabels>> = {
  line: {
    first: { primaryLabel: 'X-axis', primaryPlaceholder: 'Select field for X-axis' },
    second: { primaryLabel: 'Y-axis', primaryPlaceholder: 'Select field for Y-axis' },
    third: {
      primaryLabel: 'Filter Field',
      primaryPlaceholder: 'Select field to filter by',
      secondaryLabel: 'Filter Value',
      secondaryPlaceholder: 'Select value',
    },
  },
  bar: {
    first: { primaryLabel: 'Field (X-axis)', primaryPlaceholder: 'Select field for bars' },
    second: {
      primaryLabel: 'Group By (Y-axis) (Optional)',
      primaryPlaceholder: 'Select field for nested bars',
    },
    third: {
      primaryLabel: 'Filter Field',
      primaryPlaceholder: 'Select field to filter by',
      secondaryLabel: 'Filter Value',
      secondaryPlaceholder: 'Select value',
    },
  },
  column: {
    first: {
      primaryLabel: 'Group By (X-axis)',
      primaryPlaceholder: 'Select field for X-axis',
    },
    second: {
      primaryLabel: 'Measure (Y-axis)',
      primaryPlaceholder: 'Select field for Y-axis',
    },
    third: {
      primaryLabel: 'Filter Field',
      primaryPlaceholder: 'Select field to filter by',
      secondaryLabel: 'Filter Value',
      secondaryPlaceholder: 'Select value',
    },
  },
  pie: {
    first: { primaryLabel: 'Segment By', primaryPlaceholder: 'Select field for segments' },
    third: {
      primaryLabel: 'Filter Field',
      primaryPlaceholder: 'Select field to filter by',
      secondaryLabel: 'Filter Value',
      secondaryPlaceholder: 'Select value',
    },
  },
  distribution_table: {
    first: { primaryLabel: 'Group By', primaryPlaceholder: 'Select field for grouping' },
    third: {
      primaryLabel: 'Filter Field',
      primaryPlaceholder: 'Select field to filter by',
      secondaryLabel: 'Filter Value',
      secondaryPlaceholder: 'Select value',
    },
  },
  total: {
    third: {
      primaryLabel: 'Filter Field',
      primaryPlaceholder: 'Select field to filter by',
      secondaryLabel: 'Filter Value',
      secondaryPlaceholder: 'Select value',
    },
  },
  percentage: {
    third: {
      primaryLabel: 'Filter Field',
      primaryPlaceholder: 'Select field to filter by',
      secondaryLabel: 'Filter Value',
      secondaryPlaceholder: 'Select value',
    },
  },
  average: {
    first: { primaryLabel: 'Average By', primaryPlaceholder: 'Select field to average' },
    third: {
      primaryLabel: 'Filter Field',
      primaryPlaceholder: 'Select field to filter by',
      secondaryLabel: 'Filter Value',
      secondaryPlaceholder: 'Select value',
    },
  },
  percentile: {
    // This 'percentile' is a StatType, not a Percentile value like 'p50'
    third: {
      primaryLabel: 'Filter Field',
      primaryPlaceholder: 'Select field to filter by',
      secondaryLabel: 'Filter Value',
      secondaryPlaceholder: 'Select value',
    },
  },
  system_health: {
    third: {
      primaryLabel: 'Filter Field',
      primaryPlaceholder: 'Select field to filter by',
      secondaryLabel: 'Filter Value',
      secondaryPlaceholder: 'Select value',
    },
  },
};
