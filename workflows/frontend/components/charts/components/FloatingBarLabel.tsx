import React from 'react';
import { formatNumber } from '@/app/utils/numbers';
import { SVGProps } from 'react';
import { formatPercentage } from '@/app/utils/numbers/formatPercentage';

interface FloatingBarLabelProps extends SVGProps<SVGGElement> {
  x: number;
  y: number;
  width: number;
  height: number;
  value: number;
  index: number;
  data: any[];
  isPercentage?: boolean;
}

export const renderFloatingBarLabel = (
  props: FloatingBarLabelProps,
): React.ReactElement<SVGElement> => {
  const { x, y, width, height, value, index, data, isPercentage } = props;

  // Return empty SVG element if no value
  if (!value) {
    return <g />;
  }

  // Determine which value to display based on mode
  let displayValue;

  if (isPercentage && data[index]._totalWeightedRate !== undefined) {
    // In percentage mode, use transfer rate if available
    displayValue = data[index]._totalWeightedRate;
  } else if (isPercentage) {
    // Fallback for percentage mode
    displayValue = data[index]._totalPercentage;
  } else {
    // Count mode
    displayValue = data[index]._total;
  }

  const yPosition = y + height / 2;

  return (
    <g>
      <text
        x={x + width + 10}
        y={yPosition + 1}
        fill="white"
        textAnchor="start"
        dominantBaseline="middle"
        className="text-sm font-medium"
      >
        {isPercentage
          ? formatPercentage(displayValue, { decimals: 1 })
          : formatNumber(displayValue, { compact: true })}
      </text>
    </g>
  );
};
