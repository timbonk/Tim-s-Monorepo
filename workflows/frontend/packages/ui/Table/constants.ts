export function parseJustifyValue(value: 'start' | 'center' | 'end') {
  return {
    start: 'left',
    center: 'center',
    end: 'right',
  }[value];
}

export const getLoaderRows = (count: number) => {
  return Array.from({ length: count }, (_, index) => ({
    key: `loader-row-${index}`,
    isLoaderRow: true,
  }));
};
