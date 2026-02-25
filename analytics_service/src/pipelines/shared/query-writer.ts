/** Known write-side tables. Constrains `table` to prevent typos / injection. */
export type IngestTable =
  | 'conversations'
  | 'analyses'
  | 'messages'
  | 'code_executions'
  | 'custom_fields'
  | 'message_custom_fields';

export interface QueryIface {
  sql: string;
  values: unknown[];
}

export interface BatchUpsertArgsIface<R extends object = object> {
  table: IngestTable;
  columns: readonly string[];
  conflictKeys: readonly string[];
  rows: R[];
  contextValues?: Record<string, unknown>;
  jsonColumns?: Set<string>;
}

export interface BatchInsertArgsIface<R extends object = object> {
  table: IngestTable;
  columns: readonly string[];
  rows: R[];
  contextValues?: Record<string, unknown>;
  jsonColumns?: Set<string>;
}

export interface InsertArgsIface<F extends object = object> {
  table: IngestTable;
  writableColumns: readonly string[];
  fields: F;
  fixedColumns?: Record<string, unknown>;
  onConflict?: {
    keys: readonly string[];
    updateColumns?: readonly string[];
    alwaysSet?: Record<string, string>;
  };
}

export interface UpdateArgsIface<F extends object = object> {
  table: IngestTable;
  writableColumns: readonly string[];
  fields: F;
  where: { column: string; value: unknown }[];
  alwaysSet?: Record<string, string>;
}

// ── Internal helper ─────────────────────────────────────────────────────────

/** Look up a column value from contextValues first, then the row, then null.
 *  JSON columns are stringified automatically. */
const resolveValue = (
  col: string,
  rowEntries: Map<string, unknown>,
  contextValues: Record<string, unknown>,
  jsonColumns: Set<string>,
): unknown => {
  const raw = contextValues[col] ?? rowEntries.get(col) ?? null;
  if (raw != null && jsonColumns.has(col)) return JSON.stringify(raw);
  return raw ?? null;
};

// ── Batch upsert (messages, code-executions) ────────────────────────────────

export const buildBatchUpsert = <R extends object>(args: BatchUpsertArgsIface<R>): QueryIface => {
  const { table, columns, conflictKeys, rows, contextValues = {}, jsonColumns = new Set() } = args;
  const colCount = columns.length;
  const conflictSet = new Set(conflictKeys);

  const valueTuples: string[] = [];
  const allValues: unknown[] = [];

  for (let i = 0; i < rows.length; i++) {
    const rowEntries = new Map(Object.entries(rows[i]!));
    const offset = i * colCount;
    const placeholders = columns.map((_, j) => `$${offset + j + 1}`).join(', ');
    valueTuples.push(`(${placeholders})`);

    for (const col of columns) {
      allValues.push(resolveValue(col, rowEntries, contextValues, jsonColumns));
    }
  }

  const updateCols = columns.filter((c) => !conflictSet.has(c));
  const updateClause = updateCols.map((c) => `${c} = EXCLUDED.${c}`).join(', ');

  const sql = `
    INSERT INTO ${table} (${columns.join(', ')})
    VALUES ${valueTuples.join(', ')}
    ON CONFLICT (${conflictKeys.join(', ')}) DO UPDATE SET
      ${updateClause}
    RETURNING *
  `;

  return { sql, values: allValues };
};

// ── Batch insert (custom-fields, message-custom-fields) ─────────────────────

export const buildBatchInsert = <R extends object>(args: BatchInsertArgsIface<R>): QueryIface => {
  const { table, columns, rows, contextValues = {}, jsonColumns = new Set() } = args;
  const colCount = columns.length;

  const valueTuples: string[] = [];
  const allValues: unknown[] = [];

  for (let i = 0; i < rows.length; i++) {
    const rowEntries = new Map(Object.entries(rows[i]!));
    const offset = i * colCount;
    const placeholders = columns.map((_, j) => `$${offset + j + 1}`).join(', ');
    valueTuples.push(`(${placeholders})`);

    for (const col of columns) {
      allValues.push(resolveValue(col, rowEntries, contextValues, jsonColumns));
    }
  }

  const sql = `
    INSERT INTO ${table} (${columns.join(', ')})
    VALUES ${valueTuples.join(', ')}
    RETURNING *
  `;

  return { sql, values: allValues };
};

// ── Single insert (conversations create, analyses fallback) ─────────────────

export const buildInsert = <F extends object>(args: InsertArgsIface<F>): QueryIface => {
  const { table, writableColumns, fields, fixedColumns = {}, onConflict } = args;
  const fieldEntries = new Map(Object.entries(fields));

  const columns: string[] = Object.keys(fixedColumns);
  const values: unknown[] = Object.values(fixedColumns);

  for (const col of writableColumns) {
    const val = fieldEntries.get(col);
    if (val !== undefined) {
      columns.push(col);
      values.push(val);
    }
  }

  const placeholders = values.map((_, i) => `$${i + 1}`).join(', ');

  let conflictClause = '';
  if (onConflict != null) {
    const parts: string[] = [];
    if (onConflict.alwaysSet != null) {
      for (const [col, expr] of Object.entries(onConflict.alwaysSet)) {
        parts.push(`${col} = ${expr}`);
      }
    }
    if (onConflict.updateColumns != null) {
      for (const col of onConflict.updateColumns) {
        parts.push(`${col} = EXCLUDED.${col}`);
      }
    }
    conflictClause = `\n    ON CONFLICT (${onConflict.keys.join(', ')}) DO UPDATE SET\n      ${parts.join(',\n      ')}`;
  }

  const sql = `
    INSERT INTO ${table} (${columns.join(', ')})
    VALUES (${placeholders})${conflictClause}
    RETURNING *
  `;

  return { sql, values };
};

// ── Single update (conversations update, analyses try-update) ───────────────

export const buildUpdate = <F extends object>(args: UpdateArgsIface<F>): QueryIface | null => {
  const { table, writableColumns, fields, where, alwaysSet = {} } = args;
  const fieldEntries = new Map(Object.entries(fields));

  const setClauses: string[] = [];
  const values: unknown[] = [];

  for (const col of writableColumns) {
    const val = fieldEntries.get(col);
    if (val !== undefined) {
      values.push(val);
      setClauses.push(`${col} = $${values.length}`);
    }
  }

  if (setClauses.length === 0 && Object.keys(alwaysSet).length === 0) return null;

  for (const [col, expr] of Object.entries(alwaysSet)) {
    setClauses.push(`${col} = ${expr}`);
  }

  const whereClauses: string[] = [];
  for (const { column, value } of where) {
    values.push(value);
    whereClauses.push(`${column} = $${values.length}`);
  }

  const sql = `
    UPDATE ${table}
    SET ${setClauses.join(', ')}
    WHERE ${whereClauses.join(' AND ')}
    RETURNING *
  `;

  return { sql, values };
};
