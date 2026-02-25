import type * as dalPsql from 'src/dal/psql/index.js';

export enum SqlTarget {
  Postgres = 'postgres',
  Clickhouse = 'clickhouse',
}

export interface RewriteOptionsIface {
  // Date range constraint (applies to created_at)
  dateRange?: {
    start: Date;
    end: Date;
  };
}

export type TableName = 'conversations' | 'analyses' | 'custom_fields';

export interface RewriteResultIface {
  where: string;
  params: unknown[];
  tables: Set<TableName>;
  // Number of custom field JOINs needed (each cf.* condition gets its own JOIN with alias cf0, cf1, etc.)
  customFieldJoinCount: number;
  // Map of alias (cf0, cf1, ...) to field name for filtering JOINs
  // Without field_name in JOIN condition, OR queries cause row duplication
  customFieldJoins: Map<string, string>;
}

export interface FieldMappingIface {
  table: TableName;
  column: string;
  type: dalPsql.Analytics.ColumnType;
  // For enum fields, maps enum names to their numeric values
  enum?: Record<string, number>;
}

// Custom field mapping (for cf.* fields)
export interface CustomFieldMappingIface {
  table: 'custom_fields';
  fieldName: string; // The custom field name (without cf. prefix)
}

export interface TransformContextIface {
  // Current implicit column (changes for field groups like `foo:(bar baz)`)
  implicitColumn: string;
  // Whether we're inside a negated parenthesized expression like `-field:(terms)`
  // Note: This is not used for negation logic (that's handled locally in transform.ts).
  // It's passed in context for ClickHouse's map key index optimization.
  isNegatedAndParenthesized: boolean;
  // Accumulated params
  params: unknown[];
  // Tables referenced by the query
  tables: Set<TableName>;
  // Counter for custom field JOIN aliases (cf0, cf1, cf2, ...)
  // Mutable - incremented each time a NEW custom field name is encountered
  customFieldJoinCount: number;
  // Map of custom field names to their JOIN aliases
  // Reusing aliases for the same field prevents Cartesian product with OR queries
  customFieldAliases: Map<string, string>;
}

// Generator function signatures
// All functions that produce values take a params array, push values to it, and return SQL with $N placeholders
export interface GeneratorIface {
  eq: (
    column: string,
    value: string,
    negated: boolean,
    type: dalPsql.Analytics.ColumnType,
    params: unknown[],
  ) => string;
  compare: (
    column: string,
    op: '>=' | '<=' | '>' | '<',
    value: string,
    type: dalPsql.Analytics.ColumnType,
    params: unknown[],
  ) => string;
  fieldSearch: (
    column: string,
    term: string,
    negated: boolean,
    prefixWildcard: boolean,
    suffixWildcard: boolean,
    type: dalPsql.Analytics.ColumnType,
    params: unknown[],
  ) => string;
  range: (
    column: string,
    min: string,
    max: string,
    inclusive: 'both' | 'none' | 'left' | 'right',
    negated: boolean,
    type: dalPsql.Analytics.ColumnType,
    params: unknown[],
  ) => string;
  isNotNull: (column: string, negated: boolean, type: dalPsql.Analytics.ColumnType) => string;
  dateRange: (column: string, start: Date, end: Date, params: unknown[]) => string;

  // Custom field methods (for cf.* fields stored in EAV table)
  // Each custom field condition gets its own JOIN, so alias identifies which JOIN (cf0, cf1, etc.)
  customFieldExists: (
    alias: string,
    fieldName: string,
    negated: boolean,
    params: unknown[],
  ) => string;
  customFieldEq: (
    alias: string,
    fieldName: string,
    value: string,
    negated: boolean,
    params: unknown[],
  ) => string;
  customFieldCompare: (
    alias: string,
    fieldName: string,
    op: '>=' | '<=' | '>' | '<',
    value: string,
    params: unknown[],
  ) => string;
  customFieldSearch: (
    alias: string,
    fieldName: string,
    term: string,
    negated: boolean,
    prefixWildcard: boolean,
    suffixWildcard: boolean,
    params: unknown[],
  ) => string;
  customFieldRange: (
    alias: string,
    fieldName: string,
    min: string,
    max: string,
    inclusive: 'both' | 'none' | 'left' | 'right',
    negated: boolean,
    params: unknown[],
  ) => string;
}
