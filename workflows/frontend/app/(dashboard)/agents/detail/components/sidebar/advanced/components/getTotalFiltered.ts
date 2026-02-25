import type { PaginatedResponse } from '@/app/(dashboard)/code_blocks/types';

export const getTotalFiltered = <T>(data: PaginatedResponse<T> | null): number | undefined => {
  const total = data?.pagination?.total;

  if (typeof total === 'number') {
    return total;
  }

  // Only fall back to page-size length if pagination metadata is fully absent.
  if (!data?.pagination) {
    return data?.results?.length ?? 0;
  }

  return undefined;
};
