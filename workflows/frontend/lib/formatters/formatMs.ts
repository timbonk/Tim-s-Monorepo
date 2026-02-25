import { formatNumber } from '@/app/utils/numbers';

export const formatDurationMs = (value: string | number): string => {
  return isNaN(Number(value))
    ? 'n/a'
    : `${formatNumber(Math.round(Number(value)), { compact: false })} ms`;
};
