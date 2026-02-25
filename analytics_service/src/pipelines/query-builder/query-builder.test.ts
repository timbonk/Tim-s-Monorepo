import { describe, it, expect } from 'vitest';
import { buildQuery } from './index.js';

describe('Query Builder', () => {
  describe('SELECT modes', () => {
    it('selects only conversation columns in conversations mode', () => {
      const result = buildQuery({
        select: 'conversations',
        teamId: 'team_123',
        limit: 10,
      });

      expect(result.sql).toContain('SELECT c.conversation_id');
      expect(result.sql).toContain('c.status');
      expect(result.sql).not.toContain('a.summary');
      expect(result.sql).not.toContain('LEFT JOIN analyses');
    });

    it('selects only analysis columns in analyses mode', () => {
      const result = buildQuery({
        select: 'analyses',
        teamId: 'team_123',
        limit: 10,
      });

      expect(result.sql).toContain('SELECT a.intent');
      expect(result.sql).toContain('a.summary');
      // SELECT clause should not include conversation columns
      expect(result.sql).toMatch(/^SELECT a\./);
      expect(result.sql).toContain('LEFT JOIN analyses');
    });

    it('selects all columns in full mode', () => {
      const result = buildQuery({
        select: 'full',
        teamId: 'team_123',
        limit: 10,
      });

      expect(result.sql).toContain('c.conversation_id');
      expect(result.sql).toContain('a.summary');
      expect(result.sql).toContain('LEFT JOIN analyses');
    });

    it('selects COUNT(*) in count mode', () => {
      const result = buildQuery({
        select: 'count',
        teamId: 'team_123',
      });

      expect(result.sql).toContain('SELECT COUNT(*) as count');
      expect(result.sql).not.toContain('LIMIT');
      expect(result.sql).not.toContain('OFFSET');
      expect(result.sql).not.toContain('ORDER BY');
    });
  });

  describe('Scoping', () => {
    it('always includes team_id in WHERE', () => {
      const result = buildQuery({
        select: 'conversations',
        teamId: 'team_123',
        limit: 10,
      });

      expect(result.sql).toContain('c.team_id = $');
      expect(result.params).toContain('team_123');
    });
  });

  describe('Lucene query integration', () => {
    it('includes Lucene query conditions', () => {
      const result = buildQuery({
        select: 'conversations',
        teamId: 'team_123',
        luceneQuery: 'status:Active',
        limit: 10,
      });

      expect(result.sql).toContain('c.status = $');
      expect(result.params).toContain(1); // Active enum value
    });

    it('joins analyses when Lucene query references analysis columns', () => {
      const result = buildQuery({
        select: 'conversations',
        teamId: 'team_123',
        luceneQuery: 'summary:error',
        limit: 10,
      });

      expect(result.sql).toContain('LEFT JOIN analyses');
      expect(result.sql).toContain('a.summary ILIKE $');
    });

    it('does not join analyses when not needed', () => {
      const result = buildQuery({
        select: 'conversations',
        teamId: 'team_123',
        luceneQuery: 'status:1',
        limit: 10,
      });

      expect(result.sql).not.toContain('LEFT JOIN analyses');
    });

    it('adds custom field JOINs when Lucene query references custom fields', () => {
      const result = buildQuery({
        select: 'conversations',
        teamId: 'team_123',
        luceneQuery: 'cf.priority:high',
        limit: 10,
      });

      expect(result.sql).toContain(
        'LEFT JOIN custom_fields cf0 ON cf0.conversation_id = c.id AND cf0.field_name = $',
      );
      expect(result.sql).toContain('cf0.field_name = $');
    });

    it('adds multiple custom field JOINs for multiple conditions', () => {
      const result = buildQuery({
        select: 'conversations',
        teamId: 'team_123',
        luceneQuery: 'cf.priority:high AND cf.region:us',
        limit: 10,
      });

      expect(result.sql).toContain(
        'LEFT JOIN custom_fields cf0 ON cf0.conversation_id = c.id AND cf0.field_name = $',
      );
      expect(result.sql).toContain(
        'LEFT JOIN custom_fields cf1 ON cf1.conversation_id = c.id AND cf1.field_name = $',
      );
      expect(result.sql).toContain('cf0.field_name = $');
      expect(result.sql).toContain('cf1.field_name = $');
    });

    it('does not add custom field JOINs when not needed', () => {
      const result = buildQuery({
        select: 'conversations',
        teamId: 'team_123',
        luceneQuery: 'status:Active',
        limit: 10,
      });

      expect(result.sql).not.toContain('LEFT JOIN custom_fields');
    });
  });

  describe('Date range', () => {
    it('includes date range conditions', () => {
      const start = new Date('2024-01-01T00:00:00Z');
      const end = new Date('2024-01-31T23:59:59Z');

      const result = buildQuery({
        select: 'conversations',
        teamId: 'team_123',
        dateRange: { start, end },
        limit: 10,
      });

      expect(result.sql).toContain('c.created_at BETWEEN $');
      expect(result.params).toContain(start);
      expect(result.params).toContain(end);
    });
  });

  describe('Pagination', () => {
    it('includes LIMIT and OFFSET', () => {
      const result = buildQuery({
        select: 'conversations',
        teamId: 'team_123',
        limit: 50,
        offset: 100,
      });

      expect(result.sql).toContain('LIMIT $');
      expect(result.sql).toContain('OFFSET $');
      expect(result.params).toContain(50);
      expect(result.params).toContain(100);
    });

    it('omits pagination for count queries', () => {
      const result = buildQuery({
        select: 'count',
        teamId: 'team_123',
        limit: 50,
        offset: 100,
      });

      expect(result.sql).not.toContain('LIMIT');
      expect(result.sql).not.toContain('OFFSET');
    });
  });

  describe('Ordering', () => {
    it('uses custom orderBy when provided', () => {
      const result = buildQuery({
        select: 'conversations',
        teamId: 'team_123',
        orderBy: { column: 'c.updated_at', direction: 'ASC' },
        limit: 10,
      });

      expect(result.sql).toContain('ORDER BY c.updated_at ASC');
    });

    it('uses default ordering when not provided', () => {
      const result = buildQuery({
        select: 'conversations',
        teamId: 'team_123',
        limit: 10,
      });

      expect(result.sql).toContain('ORDER BY c.created_at DESC');
    });

    it('omits ordering for count queries', () => {
      const result = buildQuery({
        select: 'count',
        teamId: 'team_123',
      });

      expect(result.sql).not.toContain('ORDER BY');
    });

    it('throws on invalid orderBy column (SQL injection prevention)', () => {
      expect(() =>
        buildQuery({
          select: 'conversations',
          teamId: 'team_123',
          orderBy: { column: '1; DROP TABLE users; --', direction: 'ASC' },
          limit: 10,
        }),
      ).toThrow("Invalid ORDER BY column: '1; DROP TABLE users; --'");
    });

    it('throws on unknown column name', () => {
      expect(() =>
        buildQuery({
          select: 'conversations',
          teamId: 'team_123',
          orderBy: { column: 'nonexistent_column', direction: 'DESC' },
          limit: 10,
        }),
      ).toThrow("Invalid ORDER BY column: 'nonexistent_column'");
    });

    it('throws on invalid orderBy direction (runtime validation)', () => {
      expect(() =>
        buildQuery({
          select: 'conversations',
          teamId: 'team_123',
          // @ts-expect-error - Testing runtime validation for non-TS callers
          orderBy: { column: 'c.created_at', direction: 'DESC; DROP TABLE users; --' },
          limit: 10,
        }),
      ).toThrow("Invalid ORDER BY direction: 'DESC; DROP TABLE users; --'");
    });

    it('includes analyses JOIN when ordering by analyses column in conversations mode', () => {
      // Regression: ORDER BY a.summary without analyses JOIN would produce invalid SQL
      const result = buildQuery({
        select: 'conversations',
        teamId: 'team_123',
        orderBy: { column: 'a.summary', direction: 'ASC' },
        limit: 10,
      });

      expect(result.sql).toContain('LEFT JOIN analyses a');
      expect(result.sql).toContain('ORDER BY a.summary ASC');
    });
  });

  describe('Full query example', () => {
    it('generates a complete query with all options', () => {
      const start = new Date('2024-01-01T00:00:00Z');
      const end = new Date('2024-01-31T23:59:59Z');

      const result = buildQuery({
        select: 'full',
        teamId: 'team_456',
        luceneQuery: 'status:Active AND summary:billing',
        dateRange: { start, end },
        orderBy: { column: 'c.created_at', direction: 'DESC' },
        limit: 20,
        offset: 40,
      });

      // Check structure (multi-line SQL)
      expect(result.sql).toMatch(/^SELECT .+\nFROM conversations c/s);
      expect(result.sql).toContain('LEFT JOIN analyses');
      expect(result.sql).toContain('WHERE');
      expect(result.sql).toContain('ORDER BY');
      expect(result.sql).toContain('LIMIT');
      expect(result.sql).toContain('OFFSET');

      // Check params are in correct order
      expect(result.params[0]).toBe(1); // status:Active -> 1
      expect(result.params).toContain('%billing%');
      expect(result.params).toContain(start);
      expect(result.params).toContain(end);
      expect(result.params).toContain('team_456');
      expect(result.params).toContain(20);
      expect(result.params).toContain(40);
    });
  });

  describe('Custom field JOIN filtering', () => {
    it('filters custom field JOIN by field_name to prevent row duplication', () => {
      // Without field_name in JOIN condition, cf.priority:high OR status:Active
      // produces N rows per conversation (where N = number of custom fields)
      // because the status condition passes on all unfiltered JOIN rows
      const result = buildQuery({
        select: 'conversations',
        teamId: 'team_123',
        luceneQuery: 'cf.priority:high OR status:Active',
        limit: 10,
      });

      // JOIN should include field_name filter (parameterized) to prevent row multiplication
      expect(result.sql).toContain('cf0.field_name = $1');
      // First param should be the field name for the JOIN
      expect(result.params[0]).toBe('priority');
    });
  });
});
