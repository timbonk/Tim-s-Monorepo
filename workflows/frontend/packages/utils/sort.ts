export enum SortDirection {
  ASC = 'asc',
  DESC = 'desc',
}

export type SortFn = <T extends unknown>(a: T, b: T, order?: SortDirection) => number;

export const numericSort = <T extends number>(a: T, b: T, order = SortDirection.ASC) =>
  order === SortDirection.ASC ? a - b : b - a;

export const stringSort = <T extends string>(a: T, b: T, order = SortDirection.ASC) =>
  order === SortDirection.ASC ? a.localeCompare(b) : b.localeCompare(a);

export const dateSort = <T extends Date>(a: T, b: T, order = SortDirection.ASC) =>
  order === SortDirection.ASC ? a.getTime() - b.getTime() : b.getTime() - a.getTime();

export const anySort = (a: unknown, b: unknown, order = SortDirection.ASC, sortFn?: SortFn) => {
  if (sortFn) {
    return sortFn(a, b, order);
  }

  if (typeof a === 'number' && typeof b === 'number') {
    return numericSort(a, b, order);
  }
  if (typeof a === 'string' && typeof b === 'string') {
    return stringSort(a, b, order);
  }
  if (a instanceof Date && b instanceof Date) {
    return dateSort(a, b, order);
  }
  return 0;
};
