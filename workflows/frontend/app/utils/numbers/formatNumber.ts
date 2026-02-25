export const formatNumber = (num: number, options?: { compact?: boolean }): string => {
  const roundedNum = Math.round(num); // Round to whole number

  if (options?.compact) {
    const units = ['', 'k', 'M', 'B', 'T'];
    const order = Math.floor(Math.log10(Math.abs(roundedNum)) / 3);
    if (order < 1) return roundedNum.toString();

    const unitName = units[order];
    const value = roundedNum / Math.pow(10, order * 3);
    return `${Number.isInteger(value) ? value : value.toFixed(1)}${unitName}`;
  }

  return new Intl.NumberFormat('en-US').format(roundedNum);
};
