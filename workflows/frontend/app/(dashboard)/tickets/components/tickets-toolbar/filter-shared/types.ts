import { CustomFieldType } from '@/app/(dashboard)/custom_fields/types';
import type { FilterHandler } from './filterHandlers';

export interface FilterCategory {
  id: string;
  label: string;
  filterKey: string;
  fieldType?: CustomFieldType;
  handler: FilterHandler;
}

export interface FilterSection {
  label: string;
  categories: FilterCategory[];
}
