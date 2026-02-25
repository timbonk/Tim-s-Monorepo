interface TruncateStringArgsIface {
  str: string;
  length?: number;
  ellipsis?: string;
}

// Truncates a string to a specified length and adds an ellipsis if truncated
export const truncateString = (args: TruncateStringArgsIface): string => {
  const { str, length, ellipsis } = { length: 30, ellipsis: '...', ...args };
  if (!str) return '';
  return str.length > length ? str.slice(0, length) + ellipsis : str;
};
