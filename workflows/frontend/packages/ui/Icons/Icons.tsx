import React, { SVGProps } from 'react';

import ArrowDownOutline12 from '@/packages/assets/nucleo/arrow-down-outline-12.svg';
import ArrowUpOutline12 from '@/packages/assets/nucleo/arrow-up-outline-12.svg';
import CheckOutline12 from '@/packages/assets/nucleo/check-outline-12.svg';
import ChevronDownOutline12 from '@/packages/assets/nucleo/chevron-down-outline-12.svg';
import ChevronExpandYOutline12 from '@/packages/assets/nucleo/chevron-expand-y-outline-12.svg';
import ChevronLeftOutline12 from '@/packages/assets/nucleo/chevron-left-outline-12.svg';
import ChevronRightOutline12 from '@/packages/assets/nucleo/chevron-right-outline-12.svg';
import ChevronUpOutline12 from '@/packages/assets/nucleo/chevron-up-outline-12.svg';
import CircularLoaderOutline24 from '@/packages/assets/nucleo/circular-loader-outline-24.svg';
import DoubleChevronLeftOutline12 from '@/packages/assets/nucleo/double-chevron-left-outline-12.svg';
import DoubleChevronRightOutline12 from '@/packages/assets/nucleo/double-chevron-right-outline-12.svg';
import MinusOutline12 from '@/packages/assets/nucleo/minus-outline-12.svg';
import XmarkOutline12 from '@/packages/assets/nucleo/xmark-outline-12.svg';

export type NucleoIconProps = SVGProps<SVGSVGElement> & {
  size?: number;
  color?: string;
  className?: string;
  ['data-slot']?: string;
};

type SvgComponent = React.FunctionComponent<React.SVGProps<SVGSVGElement>>;

const makeIcon = (name: string, Svg: SvgComponent, defaultSize = 12) => {
  const Component = ({
    size = defaultSize,
    color,
    className,
    'data-slot': dataSlot,
    style,
    ...props
  }: NucleoIconProps) => (
    <span
      className={className}
      style={{
        color,
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        flexShrink: 0,
        ...(style ?? {}),
      }}
      data-slot={dataSlot}
    >
      <Svg width={size} height={size} {...props} />
    </span>
  );
  Component.displayName = name;
  return Component;
};

export const IconArrowDownOutline12 = makeIcon('IconArrowDownOutline12', ArrowDownOutline12);
export const IconArrowUpOutline12 = makeIcon('IconArrowUpOutline12', ArrowUpOutline12);
export const IconCheckOutline12 = makeIcon('IconCheckOutline12', CheckOutline12);
export const IconChevronDownOutline12 = makeIcon('IconChevronDownOutline12', ChevronDownOutline12);
export const IconChevronExpandYOutline12 = makeIcon(
  'IconChevronExpandYOutline12',
  ChevronExpandYOutline12,
);
export const IconChevronLeftOutline12 = makeIcon('IconChevronLeftOutline12', ChevronLeftOutline12);
export const IconChevronRightOutline12 = makeIcon(
  'IconChevronRightOutline12',
  ChevronRightOutline12,
);
export const IconChevronUpOutline12 = makeIcon('IconChevronUpOutline12', ChevronUpOutline12);
export const IconMinusOutline12 = makeIcon('IconMinusOutline12', MinusOutline12);
export const IconXmarkOutline12 = makeIcon('IconXmarkOutline12', XmarkOutline12);
export const IconDoubleChevronLeftOutline12 = makeIcon(
  'IconDoubleChevronLeftOutline12',
  DoubleChevronLeftOutline12,
);
export const IconDoubleChevronRightOutline12 = makeIcon(
  'IconDoubleChevronRightOutline12',
  DoubleChevronRightOutline12,
);

// Named to match the original nucleo import (nucleo-core-fill-24 / IconCircularLoaderFill24)
export const IconCircularLoaderFill24 = makeIcon(
  'IconCircularLoaderFill24',
  CircularLoaderOutline24,
);
