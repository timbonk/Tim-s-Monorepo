export const getLastVisibleStackedKeyForEntry = (entry: any, keys: string[]) => {
  return [...keys].reverse().find((key) => {
    const value = entry[key];
    return typeof value === 'number' && value > 0;
  });
};
