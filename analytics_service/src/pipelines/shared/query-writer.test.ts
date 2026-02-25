import { describe, it, expect } from 'vitest';
import { buildBatchUpsert, buildBatchInsert, buildInsert, buildUpdate } from './query-writer.js';

// ── Helpers ─────────────────────────────────────────────────────────────────

/** Collapse whitespace so we can assert on SQL fragments without caring about indentation. */
const normalize = (sql: string): string => sql.replace(/\s+/g, ' ').trim();

// ── buildBatchUpsert ────────────────────────────────────────────────────────

describe('buildBatchUpsert', () => {
  it('generates correct SQL and values for a single row', () => {
    const result = buildBatchUpsert({
      table: 'messages',
      columns: ['conversation_id', 'org_id', 'message_index', 'role', 'content'],
      conflictKeys: ['conversation_id', 'message_index'],
      rows: [{ message_index: 0, role: 1, content: 'hello' }],
      contextValues: { conversation_id: 'uuid-1', org_id: 'org-1' },
    });

    const sql = normalize(result.sql);
    expect(sql).toContain('INSERT INTO messages');
    expect(sql).toContain('($1, $2, $3, $4, $5)');
    expect(sql).toContain('ON CONFLICT (conversation_id, message_index) DO UPDATE SET');
    expect(sql).toContain('org_id = EXCLUDED.org_id');
    expect(sql).toContain('role = EXCLUDED.role');
    expect(sql).toContain('content = EXCLUDED.content');
    // Conflict keys should NOT appear in the update clause
    expect(sql).not.toMatch(/SET.*conversation_id = EXCLUDED/);
    expect(sql).not.toMatch(/SET.*message_index = EXCLUDED/);
    expect(sql).toContain('RETURNING *');

    expect(result.values).toEqual(['uuid-1', 'org-1', 0, 1, 'hello']);
  });

  it('generates correct placeholders for multiple rows', () => {
    const result = buildBatchUpsert({
      table: 'messages',
      columns: ['conversation_id', 'message_index', 'role'],
      conflictKeys: ['conversation_id', 'message_index'],
      rows: [
        { message_index: 0, role: 1 },
        { message_index: 1, role: 2 },
      ],
      contextValues: { conversation_id: 'uuid-1' },
    });

    const sql = normalize(result.sql);
    expect(sql).toContain('($1, $2, $3), ($4, $5, $6)');
    expect(result.values).toEqual(['uuid-1', 0, 1, 'uuid-1', 1, 2]);
  });

  it('serializes JSON columns to strings', () => {
    const toolCalls = [{ name: 'search', args: { q: 'test' } }];
    const result = buildBatchUpsert({
      table: 'messages',
      columns: ['conversation_id', 'tool_calls'],
      conflictKeys: ['conversation_id'],
      rows: [{ tool_calls: toolCalls }],
      contextValues: { conversation_id: 'uuid-1' },
      jsonColumns: new Set(['tool_calls']),
    });

    expect(result.values[1]).toBe(JSON.stringify(toolCalls));
  });

  it('resolves missing row fields to null', () => {
    const result = buildBatchUpsert({
      table: 'messages',
      columns: ['conversation_id', 'content', 'speech_id'],
      conflictKeys: ['conversation_id'],
      rows: [{ content: 'hi' }], // speech_id not provided
      contextValues: { conversation_id: 'uuid-1' },
    });

    expect(result.values).toEqual(['uuid-1', 'hi', null]);
  });

  it('prefers contextValues over row values for the same column', () => {
    const result = buildBatchUpsert({
      table: 'messages',
      columns: ['conversation_id', 'org_id'],
      conflictKeys: ['conversation_id'],
      rows: [{ org_id: 'row-org' }],
      contextValues: { conversation_id: 'uuid-1', org_id: 'context-org' },
    });

    // contextValues should win
    expect(result.values).toEqual(['uuid-1', 'context-org']);
  });
});

// ── buildBatchInsert ────────────────────────────────────────────────────────

describe('buildBatchInsert', () => {
  it('generates INSERT without ON CONFLICT', () => {
    const result = buildBatchInsert({
      table: 'custom_fields',
      columns: ['conversation_id', 'org_id', 'field_name', 'string_val'],
      rows: [{ field_name: 'priority', string_val: 'high' }],
      contextValues: { conversation_id: 'uuid-1', org_id: 'org-1' },
    });

    const sql = normalize(result.sql);
    expect(sql).toContain('INSERT INTO custom_fields');
    expect(sql).toContain('($1, $2, $3, $4)');
    expect(sql).not.toContain('ON CONFLICT');
    expect(sql).toContain('RETURNING *');

    expect(result.values).toEqual(['uuid-1', 'org-1', 'priority', 'high']);
  });

  it('handles multiple rows with JSON serialization', () => {
    const jsonVal = { nested: true };
    const result = buildBatchInsert({
      table: 'custom_fields',
      columns: ['conversation_id', 'field_name', 'json_val'],
      rows: [
        { field_name: 'meta', json_val: jsonVal },
        { field_name: 'tags', json_val: null },
      ],
      contextValues: { conversation_id: 'uuid-1' },
      jsonColumns: new Set(['json_val']),
    });

    expect(result.values).toEqual([
      'uuid-1',
      'meta',
      JSON.stringify(jsonVal),
      'uuid-1',
      'tags',
      null, // null should NOT be stringified
    ]);
  });
});

// ── buildInsert ─────────────────────────────────────────────────────────────

describe('buildInsert', () => {
  it('generates INSERT with fixedColumns first, then writable fields', () => {
    const result = buildInsert({
      table: 'conversations',
      writableColumns: ['team_id', 'medium', 'status'],
      fields: { team_id: 't-1', medium: 1, status: 2 },
      fixedColumns: { conversation_id: 'conv-1', org_id: 'org-1' },
    });

    const sql = normalize(result.sql);
    expect(sql).toContain('INSERT INTO conversations');
    expect(sql).toContain('(conversation_id, org_id, team_id, medium, status)');
    expect(sql).toContain('($1, $2, $3, $4, $5)');
    expect(sql).not.toContain('ON CONFLICT');
    expect(sql).toContain('RETURNING *');

    // fixedColumns values come first
    expect(result.values).toEqual(['conv-1', 'org-1', 't-1', 1, 2]);
  });

  it('skips undefined fields in the writable list', () => {
    const result = buildInsert({
      table: 'conversations',
      writableColumns: ['team_id', 'medium', 'experiment_id'],
      fields: { team_id: 't-1', medium: 1 }, // experiment_id not provided
      fixedColumns: { conversation_id: 'conv-1' },
    });

    expect(result.values).toEqual(['conv-1', 't-1', 1]);
    const sql = normalize(result.sql);
    expect(sql).not.toContain('experiment_id');
  });

  it('generates ON CONFLICT with alwaysSet and updateColumns', () => {
    const result = buildInsert({
      table: 'analyses',
      writableColumns: ['intent', 'sentiment'],
      fields: { intent: 'billing', sentiment: 3 },
      fixedColumns: { conversation_id: 'uuid-1', org_id: 'org-1' },
      onConflict: {
        keys: ['conversation_id'],
        updateColumns: ['intent', 'sentiment'],
        alwaysSet: { updated_at: 'NOW()' },
      },
    });

    const sql = normalize(result.sql);
    expect(sql).toContain('ON CONFLICT (conversation_id) DO UPDATE SET');
    expect(sql).toContain('updated_at = NOW()');
    expect(sql).toContain('intent = EXCLUDED.intent');
    expect(sql).toContain('sentiment = EXCLUDED.sentiment');
  });

  it('generates ON CONFLICT with only alwaysSet (no updateColumns)', () => {
    const result = buildInsert({
      table: 'analyses',
      writableColumns: [],
      fields: {},
      fixedColumns: { conversation_id: 'uuid-1', org_id: 'org-1' },
      onConflict: {
        keys: ['conversation_id'],
        alwaysSet: { updated_at: 'NOW()' },
      },
    });

    const sql = normalize(result.sql);
    expect(sql).toContain('ON CONFLICT (conversation_id) DO UPDATE SET');
    expect(sql).toContain('updated_at = NOW()');
    // No EXCLUDED columns
    expect(sql).not.toContain('EXCLUDED');
  });
});

// ── buildUpdate ─────────────────────────────────────────────────────────────

describe('buildUpdate', () => {
  it('generates UPDATE with SET and WHERE clauses', () => {
    const result = buildUpdate({
      table: 'conversations',
      writableColumns: ['status', 'finished_at'],
      fields: { status: 4, finished_at: '2024-01-15T12:00:00Z' },
      where: [
        { column: 'conversation_id', value: 'conv-1' },
        { column: 'org_id', value: 'org-1' },
      ],
      alwaysSet: { updated_at: 'NOW()' },
    });

    expect(result).not.toBeNull();
    const sql = normalize(result!.sql);
    expect(sql).toContain('UPDATE conversations');
    expect(sql).toContain('status = $1');
    expect(sql).toContain('finished_at = $2');
    expect(sql).toContain('updated_at = NOW()');
    expect(sql).toContain('WHERE conversation_id = $3 AND org_id = $4');
    expect(sql).toContain('RETURNING *');

    expect(result!.values).toEqual([4, '2024-01-15T12:00:00Z', 'conv-1', 'org-1']);
  });

  it('returns null when no fields to update and no alwaysSet', () => {
    const result = buildUpdate({
      table: 'conversations',
      writableColumns: ['status'],
      fields: {}, // nothing provided
      where: [{ column: 'id', value: 'uuid-1' }],
    });

    expect(result).toBeNull();
  });

  it('generates UPDATE with only alwaysSet (no field values)', () => {
    const result = buildUpdate({
      table: 'conversations',
      writableColumns: ['status'],
      fields: {}, // nothing provided
      where: [{ column: 'id', value: 'uuid-1' }],
      alwaysSet: { updated_at: 'NOW()' },
    });

    expect(result).not.toBeNull();
    const sql = normalize(result!.sql);
    expect(sql).toContain('SET updated_at = NOW()');
    expect(sql).toContain('WHERE id = $1');
    expect(result!.values).toEqual(['uuid-1']);
  });

  it('only includes fields present in writableColumns', () => {
    const result = buildUpdate({
      table: 'conversations',
      writableColumns: ['status'],
      fields: { status: 4, team_id: 'sneaky' }, // team_id not in writableColumns
      where: [{ column: 'id', value: 'uuid-1' }],
      alwaysSet: { updated_at: 'NOW()' },
    });

    expect(result).not.toBeNull();
    const sql = normalize(result!.sql);
    expect(sql).toContain('status = $1');
    expect(sql).not.toContain('team_id');
    // Only status value + where value
    expect(result!.values).toEqual([4, 'uuid-1']);
  });
});

// ── Placeholder math correctness ────────────────────────────────────────────

describe('Placeholder math', () => {
  it('produces sequential placeholders across multiple batch rows', () => {
    const result = buildBatchUpsert({
      table: 'code_executions',
      columns: ['conversation_id', 'call_index', 'tool_name'],
      conflictKeys: ['conversation_id', 'call_index'],
      rows: [
        { call_index: 0, tool_name: 'search' },
        { call_index: 1, tool_name: 'lookup' },
        { call_index: 2, tool_name: 'send' },
      ],
      contextValues: { conversation_id: 'uuid-1' },
    });

    const sql = normalize(result.sql);
    expect(sql).toContain('($1, $2, $3), ($4, $5, $6), ($7, $8, $9)');
    expect(result.values).toHaveLength(9);
  });

  it('WHERE placeholders come after SET placeholders in buildUpdate', () => {
    const result = buildUpdate({
      table: 'analyses',
      writableColumns: ['intent', 'sentiment', 'summary'],
      fields: { intent: 'billing', sentiment: 3, summary: 'Customer asked about billing' },
      where: [{ column: 'conversation_id', value: 'uuid-1' }],
      alwaysSet: { updated_at: 'NOW()' },
    });

    expect(result).not.toBeNull();
    // 3 SET values + 1 WHERE value = $4
    expect(result!.values).toEqual(['billing', 3, 'Customer asked about billing', 'uuid-1']);
    const sql = normalize(result!.sql);
    expect(sql).toContain('WHERE conversation_id = $4');
  });
});

// ── Edge cases ──────────────────────────────────────────────────────────────

describe('Edge cases', () => {
  it('handles empty fixedColumns in buildInsert', () => {
    const result = buildInsert({
      table: 'analyses',
      writableColumns: ['intent'],
      fields: { intent: 'refund' },
    });

    const sql = normalize(result.sql);
    expect(sql).toContain('(intent)');
    expect(sql).toContain('($1)');
    expect(result.values).toEqual(['refund']);
  });

  it('handles null values in JSON columns (should not stringify)', () => {
    const result = buildBatchUpsert({
      table: 'messages',
      columns: ['conversation_id', 'sources'],
      conflictKeys: ['conversation_id'],
      rows: [{ sources: null }],
      contextValues: { conversation_id: 'uuid-1' },
      jsonColumns: new Set(['sources']),
    });

    // null should stay as null, not become the string "null"
    expect(result.values).toEqual(['uuid-1', null]);
  });

  it('handles undefined row values in JSON columns (should resolve to null)', () => {
    const result = buildBatchUpsert({
      table: 'messages',
      columns: ['conversation_id', 'variable_store'],
      conflictKeys: ['conversation_id'],
      rows: [{}], // variable_store not provided at all
      contextValues: { conversation_id: 'uuid-1' },
      jsonColumns: new Set(['variable_store']),
    });

    expect(result.values).toEqual(['uuid-1', null]);
  });
});
