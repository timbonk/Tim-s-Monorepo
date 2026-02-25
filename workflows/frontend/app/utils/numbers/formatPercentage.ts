interface FormatPercentageOptions {
  decimals?: number;
  roundLargeValues?: boolean;
}

export const formatPercentage = (
  value: number | undefined,
  options: FormatPercentageOptions = {},
) => {
  const { decimals = 1, roundLargeValues = false } = options;

  if (value === undefined || value === 0) {
    return '0%';
  }

  // For 1 decimal place, show "<0.1%" for very small values
  // For 0 decimal places, show "<1%" for very small values
  const threshold = decimals === 0 ? 1 : 0.1;
  if (value > 0 && value < threshold) {
    return `<${threshold}%`;
  }

  // Round to whole number if absolute value is >= 10% and roundLargeValues is true
  if (roundLargeValues) {
    const absValue = Math.abs(value);
    if (absValue >= 10) {
      return `${Math.round(value)}%`;
    }
  }

  return `${value?.toFixed(decimals)}%`;
};
