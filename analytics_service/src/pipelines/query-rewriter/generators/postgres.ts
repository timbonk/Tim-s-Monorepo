import type { GeneratorIface } from 'src/pipelines/query-rewriter/types.js';
import type * as dalPsql from 'src/dal/psql/index.js';
import * as Util from 'src/util/index.js';

// Push a value to params and return the placeholder
const addParam = (params: unknown[], value: unknown): string => {
  params.push(value);
  return `$${params.length}`;
};

// Validate that a value can be coerced to the expected type
const validateValueForType = (
  value: string,
  type: dalPsql.Analytics.ColumnType,
  context: string,
): void => {
  if (type === 'boolean') {
    const lower = value.toLowerCase();
    if (lower !== 'true' && lower !== 'false' && lower !== '1' && lower !== '0') {
      throw new Error(`Invalid boolean value '${value}' ${context}`);
    }
  }

  if (type === 'number') {
    if (Util.String.parseRealNumber(value) == null) {
      throw new Error(`Invalid numeric value '${value}' ${context}`);
    }
  }

  if (type === 'timestamp') {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) {
      throw new Error(`Invalid timestamp value '${value}' ${context}`);
    }
  }
};

// Convert string value to appropriate type for parameterization
// Assumes validation has already been done if needed
const coerceValue = (value: string, type: dalPsql.Analytics.ColumnType): unknown => {
  if (type === 'boolean') {
    const lower = value.toLowerCase();
    if (lower === 'true' || lower === '1') return true;
    if (lower === 'false' || lower === '0') return false;
    return value;
  }

  if (type === 'number') {
    const num = Util.String.parseRealNumber(value);
    if (num != null) return num;
    return value;
  }

  if (type === 'timestamp') {
    const date = new Date(value);
    if (!Number.isNaN(date.getTime())) return date;
    return value;
  }

  return value;
};

// Infer the type of a value for custom fields based on the value's syntax.
// This is a heuristic: "true"/"false" -> boolean, numeric strings -> number, else string.
//
// TODO: Replace type inference with validation against the team's defined custom fields.
// Custom fields have explicit types in their definitions, so we should:
// 1. Look up the custom field by name from the team's custom field list
// 2. Use the field's declared type instead of inferring from the value
// 3. Throw an error if the custom field doesn't exist (typo protection)
// This would catch type mismatches (e.g., querying a boolean field with a number)
// and provide better error messages.
type InferredType = 'boolean' | 'number' | 'string';

const inferValueType = (value: string): InferredType => {
  const lower = value.toLowerCase();
  if (lower === 'true' || lower === 'false') {
    return 'boolean';
  }
  if (Util.String.parseRealNumber(value) != null) {
    return 'number';
  }
  return 'string';
};

// Get the appropriate column and coerced value for a custom field based on inferred type
const getCustomFieldColumn = (value: string): { column: string; coercedValue: unknown } => {
  const inferredType = inferValueType(value);
  switch (inferredType) {
    case 'boolean': {
      const lower = value.toLowerCase();
      return { column: 'cf.boolean_val', coercedValue: lower === 'true' };
    }
    case 'number':
      return { column: 'cf.number_val', coercedValue: Util.String.parseRealNumber(value) };
    case 'string':
    default:
      return { column: 'cf.string_val', coercedValue: value };
  }
};

const eq = (
  column: string,
  value: string,
  negated: boolean,
  type: dalPsql.Analytics.ColumnType,
  params: unknown[],
): string => {
  // Validate value can be coerced to the expected type (prevents Postgres runtime errors)
  validateValueForType(value, type, `for equality check on '${column}'`);

  const op = negated ? '!=' : '=';
  const coerced = coerceValue(value, type);

  if (type === 'array') {
    // For arrays, check if value is contained in the array
    const placeholder = addParam(params, coerced);
    if (negated) {
      return `(NOT (${placeholder} = ANY(${column})))`;
    }
    return `(${placeholder} = ANY(${column}))`;
  }

  const placeholder = addParam(params, coerced);
  return `(${column} ${op} ${placeholder})`;
};

const compare = (
  column: string,
  op: '>=' | '<=' | '>' | '<',
  value: string,
  type: dalPsql.Analytics.ColumnType,
  params: unknown[],
): string => {
  validateValueForType(value, type, `for comparison on '${column}'`);
  const coerced = coerceValue(value, type);
  const placeholder = addParam(params, coerced);
  return `(${column} ${op} ${placeholder})`;
};

const fieldSearch = (
  column: string,
  term: string,
  negated: boolean,
  prefixWildcard: boolean,
  suffixWildcard: boolean,
  type: dalPsql.Analytics.ColumnType,
  params: unknown[],
): string => {
  // For boolean, number, and timestamp types, use equality (ILIKE is only valid for text)
  if (type === 'boolean' || type === 'number' || type === 'timestamp') {
    return eq(column, term, negated, type, params);
  }

  if (type === 'array') {
    // For arrays, convert to space-separated string and use ILIKE
    const pattern = buildLikePattern(term, prefixWildcard, suffixWildcard);
    const placeholder = addParam(params, pattern);
    if (negated) {
      return `(array_to_string(${column}, ' ') NOT ILIKE ${placeholder})`;
    }
    return `(array_to_string(${column}, ' ') ILIKE ${placeholder})`;
  }

  // For strings, use ILIKE for case-insensitive matching
  const pattern = buildLikePattern(term, prefixWildcard, suffixWildcard);
  const placeholder = addParam(params, pattern);
  const op = negated ? 'NOT ILIKE' : 'ILIKE';
  return `(${column} ${op} ${placeholder})`;
};

const range = (
  column: string,
  min: string,
  max: string,
  inclusive: 'both' | 'none' | 'left' | 'right',
  negated: boolean,
  type: dalPsql.Analytics.ColumnType,
  params: unknown[],
): string => {
  // Handle wildcard bounds (* means unbounded)
  const hasMinBound = min !== '*';
  const hasMaxBound = max !== '*';

  // Validate before coercing
  if (hasMinBound) {
    validateValueForType(min, type, `for range minimum on '${column}'`);
  }
  if (hasMaxBound) {
    validateValueForType(max, type, `for range maximum on '${column}'`);
  }

  const minVal = coerceValue(min, type);
  const maxVal = coerceValue(max, type);

  let condition: string;

  if (!hasMinBound && !hasMaxBound) {
    // [* TO *] - matches everything non-null
    condition = `(${column} IS NOT NULL)`;
  } else if (!hasMinBound) {
    // [* TO max]
    const maxOp = inclusive === 'both' || inclusive === 'right' ? '<=' : '<';
    const placeholder = addParam(params, maxVal);
    condition = `(${column} ${maxOp} ${placeholder})`;
  } else if (!hasMaxBound) {
    // [min TO *]
    const minOp = inclusive === 'both' || inclusive === 'left' ? '>=' : '>';
    const placeholder = addParam(params, minVal);
    condition = `(${column} ${minOp} ${placeholder})`;
  } else if (inclusive === 'both') {
    const minPlaceholder = addParam(params, minVal);
    const maxPlaceholder = addParam(params, maxVal);
    condition = `(${column} BETWEEN ${minPlaceholder} AND ${maxPlaceholder})`;
  } else {
    const minOp = inclusive === 'left' ? '>=' : '>';
    const maxOp = inclusive === 'right' ? '<=' : '<';
    const minPlaceholder = addParam(params, minVal);
    const maxPlaceholder = addParam(params, maxVal);
    condition = `(${column} ${minOp} ${minPlaceholder} AND ${column} ${maxOp} ${maxPlaceholder})`;
  }

  if (negated) {
    return `(NOT ${condition})`;
  }
  return condition;
};

const isNotNull = (
  column: string,
  negated: boolean,
  type: dalPsql.Analytics.ColumnType,
): string => {
  if (negated) {
    if (type === 'string') {
      return `(${column} IS NULL OR ${column} = '')`;
    }
    if (type === 'array') {
      return `(${column} IS NULL OR ${column} = '{}')`;
    }
    return `(${column} IS NULL)`;
  }
  if (type === 'string') {
    return `(${column} IS NOT NULL AND ${column} != '')`;
  }
  if (type === 'array') {
    return `(${column} IS NOT NULL AND ${column} != '{}')`;
  }
  return `(${column} IS NOT NULL)`;
};

const dateRange = (column: string, start: Date, end: Date, params: unknown[]): string => {
  const startPlaceholder = addParam(params, start);
  const endPlaceholder = addParam(params, end);
  return `(${column} BETWEEN ${startPlaceholder} AND ${endPlaceholder})`;
};

// Escape special characters in LIKE patterns
const escapeLikePattern = (value: string): string => {
  return value.replace(/\\/g, '\\\\').replace(/%/g, '\\%').replace(/_/g, '\\_');
};

// Build ILIKE pattern with optional prefix/suffix wildcards
const buildLikePattern = (
  term: string,
  prefixWildcard: boolean,
  suffixWildcard: boolean,
): string => {
  const escaped = escapeLikePattern(term);
  if (prefixWildcard && suffixWildcard) {
    return `%${escaped}%`;
  }
  if (prefixWildcard) {
    return `%${escaped}`;
  }
  if (suffixWildcard) {
    return `${escaped}%`;
  }
  // Default: contains match
  return `%${escaped}%`;
};

// Custom field methods - generate WHERE conditions for JOINed custom_fields table
// Each custom field condition gets its own JOIN with a unique alias (cf0, cf1, etc.)
// The JOIN is added by the query-builder based on customFieldJoinCount

const customFieldExists = (
  alias: string,
  fieldName: string,
  negated: boolean,
  params: unknown[],
): string => {
  const fieldNamePlaceholder = addParam(params, fieldName);
  // For existence check, we just need the field_name to match (the JOIN ensures the row exists)
  // For negated, we need a LEFT JOIN and check for NULL - but that's handled differently
  // For now, existence with INNER JOIN means the field exists
  if (negated) {
    // Negated existence is tricky with JOINs - we'd need LEFT JOIN + IS NULL
    // For simplicity, we check that the value columns are all NULL (field exists but has no value)
    // Actually, for "field does not exist", we need a different approach
    // TODO: Handle negated existence properly - may need LEFT JOIN support
    return `(${alias}.field_name IS NULL OR ${alias}.field_name != ${fieldNamePlaceholder})`;
  }
  return `(${alias}.field_name = ${fieldNamePlaceholder})`;
};

const customFieldEq = (
  alias: string,
  fieldName: string,
  value: string,
  negated: boolean,
  params: unknown[],
): string => {
  const fieldNamePlaceholder = addParam(params, fieldName);
  const { column, coercedValue } = getCustomFieldColumn(value);
  const valuePlaceholder = addParam(params, coercedValue);
  const aliasedColumn = column.replace('cf.', `${alias}.`);
  const op = negated ? '!=' : '=';
  return `(${alias}.field_name = ${fieldNamePlaceholder} AND ${aliasedColumn} ${op} ${valuePlaceholder})`;
};

const customFieldCompare = (
  alias: string,
  fieldName: string,
  op: '>=' | '<=' | '>' | '<',
  value: string,
  params: unknown[],
): string => {
  const num = Util.String.parseRealNumber(value);
  if (num == null) {
    throw new Error(
      `Invalid numeric value '${value}' for comparison on custom field 'cf.${fieldName}'`,
    );
  }
  const fieldNamePlaceholder = addParam(params, fieldName);
  const valuePlaceholder = addParam(params, num);
  return `(${alias}.field_name = ${fieldNamePlaceholder} AND ${alias}.number_val ${op} ${valuePlaceholder})`;
};

const customFieldSearch = (
  alias: string,
  fieldName: string,
  term: string,
  negated: boolean,
  prefixWildcard: boolean,
  suffixWildcard: boolean,
  params: unknown[],
): string => {
  const fieldNamePlaceholder = addParam(params, fieldName);
  const hasWildcard = prefixWildcard || suffixWildcard;

  // Check if term looks like a boolean or number for exact match
  const inferredType = inferValueType(term);
  if (inferredType === 'boolean') {
    if (hasWildcard) {
      throw new Error('Wildcards not supported for boolean custom field values');
    }
    const boolValue = term.toLowerCase() === 'true';
    const valuePlaceholder = addParam(params, boolValue);
    const op = negated ? '!=' : '=';
    return `(${alias}.field_name = ${fieldNamePlaceholder} AND ${alias}.boolean_val ${op} ${valuePlaceholder})`;
  }
  if (inferredType === 'number') {
    if (hasWildcard) {
      throw new Error('Wildcards not supported for numeric custom field values');
    }
    const numValue = Util.String.parseRealNumber(term);
    const valuePlaceholder = addParam(params, numValue);
    const op = negated ? '!=' : '=';
    return `(${alias}.field_name = ${fieldNamePlaceholder} AND ${alias}.number_val ${op} ${valuePlaceholder})`;
  }

  // String search with ILIKE
  const pattern = buildLikePattern(term, prefixWildcard, suffixWildcard);
  const valuePlaceholder = addParam(params, pattern);
  const op = negated ? 'NOT ILIKE' : 'ILIKE';
  return `(${alias}.field_name = ${fieldNamePlaceholder} AND ${alias}.string_val ${op} ${valuePlaceholder})`;
};

const customFieldRange = (
  alias: string,
  fieldName: string,
  min: string,
  max: string,
  inclusive: 'both' | 'none' | 'left' | 'right',
  negated: boolean,
  params: unknown[],
): string => {
  // Handle wildcard bounds (* means unbounded)
  const hasMinBound = min !== '*';
  const hasMaxBound = max !== '*';

  // Validate numeric values before adding any params
  let minNum: number | null = null;
  let maxNum: number | null = null;

  if (hasMinBound) {
    minNum = Util.String.parseRealNumber(min);
    if (minNum == null) {
      throw new Error(
        `Invalid numeric value '${min}' for range minimum on custom field 'cf.${fieldName}'`,
      );
    }
  }
  if (hasMaxBound) {
    maxNum = Util.String.parseRealNumber(max);
    if (maxNum == null) {
      throw new Error(
        `Invalid numeric value '${max}' for range maximum on custom field 'cf.${fieldName}'`,
      );
    }
  }

  const fieldNamePlaceholder = addParam(params, fieldName);

  let valueCondition: string;

  if (!hasMinBound && !hasMaxBound) {
    // [* TO *] - matches everything with a numeric value
    valueCondition = `${alias}.number_val IS NOT NULL`;
  } else if (!hasMinBound) {
    const maxOp = inclusive === 'both' || inclusive === 'right' ? '<=' : '<';
    const maxPlaceholder = addParam(params, maxNum);
    valueCondition = `${alias}.number_val ${maxOp} ${maxPlaceholder}`;
  } else if (!hasMaxBound) {
    const minOp = inclusive === 'both' || inclusive === 'left' ? '>=' : '>';
    const minPlaceholder = addParam(params, minNum);
    valueCondition = `${alias}.number_val ${minOp} ${minPlaceholder}`;
  } else if (inclusive === 'both') {
    const minPlaceholder = addParam(params, minNum);
    const maxPlaceholder = addParam(params, maxNum);
    valueCondition = `${alias}.number_val BETWEEN ${minPlaceholder} AND ${maxPlaceholder}`;
  } else {
    const minOp = inclusive === 'left' ? '>=' : '>';
    const maxOp = inclusive === 'right' ? '<=' : '<';
    const minPlaceholder = addParam(params, minNum);
    const maxPlaceholder = addParam(params, maxNum);
    valueCondition = `${alias}.number_val ${minOp} ${minPlaceholder} AND ${alias}.number_val ${maxOp} ${maxPlaceholder}`;
  }

  if (negated) {
    // Keep field_name match, negate only the value condition
    // Using NOT(...) around everything would match other custom field rows via De Morgan's law
    return `(${alias}.field_name = ${fieldNamePlaceholder} AND NOT (${valueCondition}))`;
  }
  return `(${alias}.field_name = ${fieldNamePlaceholder} AND ${valueCondition})`;
};

export const postgresGenerator: GeneratorIface = {
  eq,
  compare,
  fieldSearch,
  range,
  isNotNull,
  dateRange,
  customFieldExists,
  customFieldEq,
  customFieldCompare,
  customFieldSearch,
  customFieldRange,
};
