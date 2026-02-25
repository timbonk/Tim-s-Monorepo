import type { FieldMappingIface, CustomFieldMappingIface } from './types.js';
import * as dalPsql from 'src/dal/psql/index.js';

// The implicit column used when searching bare terms (e.g., `error` without a field prefix)
export const IMPLICIT_COLUMN = 'summary';

// Date column used for dateRange filtering
export const DATE_COLUMN = 'c.created_at';

// Custom field prefix
export const CUSTOM_FIELD_PREFIX = 'cf.';

export const resolveField = (fieldName: string): FieldMappingIface | null => {
  const metadata = dalPsql.Analytics.FIELD_METADATA[fieldName];
  if (metadata == null) {
    return null;
  }
  const result: FieldMappingIface = {
    table: metadata.table,
    column: metadata.column,
    type: metadata.type,
  };
  if (metadata.enum != null) {
    result.enum = metadata.enum;
  }
  return result;
};

export const isCustomField = (fieldName: string): boolean => {
  return fieldName.startsWith(CUSTOM_FIELD_PREFIX);
};

export const resolveCustomField = (fieldName: string): CustomFieldMappingIface | null => {
  if (!isCustomField(fieldName)) {
    return null;
  }
  const customFieldName = fieldName.slice(CUSTOM_FIELD_PREFIX.length);
  if (customFieldName.length === 0) {
    return null;
  }
  return {
    table: 'custom_fields',
    fieldName: customFieldName,
  };
};

export const getImplicitFieldMapping = (): FieldMappingIface => {
  const mapping = resolveField(IMPLICIT_COLUMN);
  if (mapping == null) {
    throw new Error(`Implicit column '${IMPLICIT_COLUMN}' not found in schema`);
  }
  return mapping;
};
