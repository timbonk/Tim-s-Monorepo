//  refund_processed -> Refund Processed
export const formatSnakeCase = (str: string): string => {
  return str.replace(/_/g, ' ').replace(/\b\w/g, (char) => char.toUpperCase());
};
