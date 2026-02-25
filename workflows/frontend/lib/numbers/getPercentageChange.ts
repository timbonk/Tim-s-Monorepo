interface GetPercentageChangeArgsIface {
  current?: number;
  previous?: number;
}

export const getPercentageChange = (args: GetPercentageChangeArgsIface): number => {
  const { current, previous } = args;
  if (!current || !previous) return 0;
  return (100 * (current - previous)) / previous;
};
