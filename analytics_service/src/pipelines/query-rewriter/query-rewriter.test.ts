import { describe, it, expect } from 'vitest';
import { rewriteLuceneQuery, SqlTarget } from './index.js';

describe('Query Rewriter', () => {
  describe('Basic Terms', () => {
    it('rewrites a single term to ILIKE on implicit column', () => {
      const result = rewriteLuceneQuery('error', SqlTarget.Postgres);
      expect(result.where).toBe('((a.summary ILIKE $1))');
      expect(result.params).toEqual(['%error%']);
    });

    it('rewrites a quoted term to ILIKE (implicit field still uses substring)', () => {
      const result = rewriteLuceneQuery('"connection failed"', SqlTarget.Postgres);
      expect(result.where).toBe('((a.summary ILIKE $1))');
      expect(result.params).toEqual(['%connection failed%']);
    });

    it('rewrites multiple terms with implicit AND', () => {
      const result = rewriteLuceneQuery('error timeout', SqlTarget.Postgres);
      expect(result.where).toBe('((a.summary ILIKE $1) AND (a.summary ILIKE $2))');
      expect(result.params).toEqual(['%error%', '%timeout%']);
    });
  });

  describe('Field Expressions', () => {
    it('rewrites a field:value expression', () => {
      const result = rewriteLuceneQuery('agent_name:support', SqlTarget.Postgres);
      expect(result.where).toBe('((c.agent_name ILIKE $1))');
      expect(result.params).toEqual(['%support%']);
    });

    it('rewrites a field:"quoted value" to exact match', () => {
      const result = rewriteLuceneQuery('agent_name:"Support Bot"', SqlTarget.Postgres);
      expect(result.where).toBe('((c.agent_name = $1))');
      expect(result.params).toEqual(['Support Bot']);
    });

    it('rewrites numeric field with number', () => {
      const result = rewriteLuceneQuery('status:1', SqlTarget.Postgres);
      expect(result.where).toBe('((c.status = $1))');
      expect(result.params).toEqual([1]);
    });

    it('rewrites boolean field', () => {
      const result = rewriteLuceneQuery('is_outbound:true', SqlTarget.Postgres);
      expect(result.where).toBe('((c.is_outbound = $1))');
      expect(result.params).toEqual([true]);
    });

    it('throws on unknown field', () => {
      expect(() => rewriteLuceneQuery('unknown_field:value', SqlTarget.Postgres)).toThrow(
        "Unknown field: 'unknown_field'",
      );
    });

    it('converts enum names to numeric values', () => {
      const result = rewriteLuceneQuery('status:Active', SqlTarget.Postgres);
      expect(result.where).toBe('((c.status = $1))');
      expect(result.params).toEqual([1]);
    });

    it('converts enum names case-insensitively', () => {
      const result = rewriteLuceneQuery('status:active', SqlTarget.Postgres);
      expect(result.where).toBe('((c.status = $1))');
      expect(result.params).toEqual([1]);
    });

    it('passes through numeric values for enum fields', () => {
      const result = rewriteLuceneQuery('status:1', SqlTarget.Postgres);
      expect(result.where).toBe('((c.status = $1))');
      expect(result.params).toEqual([1]);
    });

    it('rewrites timestamp field search as equality (not ILIKE)', () => {
      const result = rewriteLuceneQuery('created_at:2024-01-15', SqlTarget.Postgres);
      expect(result.where).toBe('((c.created_at = $1))');
      expect(result.params[0]).toBeInstanceOf(Date);
    });
  });

  describe('Boolean Operators', () => {
    it('rewrites AND operator', () => {
      const result = rewriteLuceneQuery('status:1 AND agent_name:support', SqlTarget.Postgres);
      expect(result.where).toBe('((c.status = $1) AND (c.agent_name ILIKE $2))');
      expect(result.params).toEqual([1, '%support%']);
    });

    it('rewrites OR operator', () => {
      const result = rewriteLuceneQuery('status:1 OR status:2', SqlTarget.Postgres);
      expect(result.where).toBe('((c.status = $1) OR (c.status = $2))');
      expect(result.params).toEqual([1, 2]);
    });

    it('rewrites NOT operator', () => {
      const result = rewriteLuceneQuery('status:1 NOT status:2', SqlTarget.Postgres);
      expect(result.where).toBe('((c.status = $1) AND NOT (c.status = $2))');
      expect(result.params).toEqual([1, 2]);
    });

    it('rewrites AND NOT operator', () => {
      const result = rewriteLuceneQuery('status:1 AND NOT status:2', SqlTarget.Postgres);
      expect(result.where).toBe('((c.status = $1) AND NOT (c.status = $2))');
      expect(result.params).toEqual([1, 2]);
    });

    it('rewrites OR NOT operator', () => {
      const result = rewriteLuceneQuery('status:1 OR NOT status:2', SqlTarget.Postgres);
      expect(result.where).toBe('((c.status = $1) OR NOT (c.status = $2))');
      expect(result.params).toEqual([1, 2]);
    });
  });

  describe('Negation', () => {
    it('rewrites negated field with -', () => {
      const result = rewriteLuceneQuery('-status:1', SqlTarget.Postgres);
      expect(result.where).toBe('((c.status != $1))');
      expect(result.params).toEqual([1]);
    });

    it('rewrites negated bare term', () => {
      const result = rewriteLuceneQuery('-error', SqlTarget.Postgres);
      expect(result.where).toBe('((a.summary NOT ILIKE $1))');
      expect(result.params).toEqual(['%error%']);
    });

    it('rewrites NOT keyword before a field group', () => {
      const result = rewriteLuceneQuery('NOT status:(1 OR 2)', SqlTarget.Postgres);
      expect(result.where).toBe('(NOT ((c.status = $1) OR (c.status = $2)))');
      expect(result.params).toEqual([1, 2]);
    });

    it('rewrites - prefix and NOT keyword on field groups to equivalent negation', () => {
      const dashResult = rewriteLuceneQuery('-status:(1 OR 2)', SqlTarget.Postgres);
      const notResult = rewriteLuceneQuery('NOT status:(1 OR 2)', SqlTarget.Postgres);
      // Both negate the group, differing only in parenthesization
      expect(dashResult.where).toBe('((NOT ((c.status = $1) OR (c.status = $2))))');
      expect(notResult.where).toBe('(NOT ((c.status = $1) OR (c.status = $2)))');
      expect(dashResult.params).toEqual(notResult.params);
    });

    it('rewrites negated term inside a field group as NOT', () => {
      const result = rewriteLuceneQuery('agent_name:(-support)', SqlTarget.Postgres);
      expect(result.where).toBe('(((c.agent_name NOT ILIKE $1)))');
      expect(result.params).toEqual(['%support%']);
    });

    it('rewrites double negation: -field:(-value)', () => {
      const result = rewriteLuceneQuery('-agent_name:(-support)', SqlTarget.Postgres);
      // Outer - negates the group, inner - negates the term → NOT(NOT ILIKE) = ILIKE
      expect(result.where).toBe('((NOT ((c.agent_name NOT ILIKE $1))))');
      expect(result.params).toEqual(['%support%']);
    });

    it('rewrites double negation without parentheses: -field:-value', () => {
      const result = rewriteLuceneQuery('-agent_name:-support', SqlTarget.Postgres);
      // Double negation cancels: -field (negate) XOR -value (negate) = no negation
      expect(result.where).toBe('((c.agent_name ILIKE $1))');
      expect(result.params).toEqual(['%support%']);
    });

    it('rewrites negated term inside a field group with multiple terms', () => {
      const result = rewriteLuceneQuery('agent_name:(support -legacy)', SqlTarget.Postgres);
      expect(result.where).toBe('(((c.agent_name ILIKE $1) AND (c.agent_name NOT ILIKE $2)))');
      expect(result.params).toEqual(['%support%', '%legacy%']);
    });

    it('rewrites negated quoted value with -field:"value" (exact match)', () => {
      const result = rewriteLuceneQuery('-agent_name:"Support Bot"', SqlTarget.Postgres);
      expect(result.where).toBe('((c.agent_name != $1))');
      expect(result.params).toEqual(['Support Bot']);
    });

    it('treats quoted negative number as literal value, not negation', () => {
      const result = rewriteLuceneQuery('csat:"-3"', SqlTarget.Postgres);
      expect(result.where).toBe('((a.csat = $1))');
      expect(result.params).toEqual([-3]);
    });
  });

  describe('Comparison Operators', () => {
    it('rewrites >= operator', () => {
      const result = rewriteLuceneQuery('call_duration_ms:>=1000', SqlTarget.Postgres);
      expect(result.where).toBe('((c.call_duration_ms >= $1))');
      expect(result.params).toEqual([1000]);
    });

    it('rewrites <= operator', () => {
      const result = rewriteLuceneQuery('call_duration_ms:<=5000', SqlTarget.Postgres);
      expect(result.where).toBe('((c.call_duration_ms <= $1))');
      expect(result.params).toEqual([5000]);
    });

    it('rewrites > operator', () => {
      const result = rewriteLuceneQuery('csat:>3', SqlTarget.Postgres);
      expect(result.where).toBe('((a.csat > $1))');
      expect(result.params).toEqual([3]);
    });

    it('rewrites < operator', () => {
      const result = rewriteLuceneQuery('csat:<3', SqlTarget.Postgres);
      expect(result.where).toBe('((a.csat < $1))');
      expect(result.params).toEqual([3]);
    });

    it('resolves enum names in comparison operators', () => {
      // status:>=Active should resolve Active to 1 (the enum value)
      const result = rewriteLuceneQuery('status:>=Active', SqlTarget.Postgres);
      expect(result.where).toBe('((c.status >= $1))');
      expect(result.params).toEqual([1]);
    });

    it('resolves enum names case-insensitively in comparison operators', () => {
      // AwaitingCustomer = 2 in ConversationStatus enum
      const result = rewriteLuceneQuery('status:<=awaitingcustomer', SqlTarget.Postgres);
      expect(result.where).toBe('((c.status <= $1))');
      expect(result.params).toEqual([2]);
    });
  });

  describe('Range Expressions', () => {
    it('rewrites inclusive range [a TO b]', () => {
      const result = rewriteLuceneQuery('csat:[1 TO 5]', SqlTarget.Postgres);
      expect(result.where).toBe('((a.csat BETWEEN $1 AND $2))');
      expect(result.params).toEqual([1, 5]);
    });

    it('rewrites exclusive range {a TO b}', () => {
      const result = rewriteLuceneQuery('csat:{1 TO 5}', SqlTarget.Postgres);
      expect(result.where).toBe('((a.csat > $1 AND a.csat < $2))');
      expect(result.params).toEqual([1, 5]);
    });

    it('rewrites left-inclusive range [a TO b}', () => {
      const result = rewriteLuceneQuery('csat:[1 TO 5}', SqlTarget.Postgres);
      expect(result.where).toBe('((a.csat >= $1 AND a.csat < $2))');
      expect(result.params).toEqual([1, 5]);
    });

    it('rewrites open-ended range [a TO *]', () => {
      const result = rewriteLuceneQuery('csat:[3 TO *]', SqlTarget.Postgres);
      expect(result.where).toBe('((a.csat >= $1))');
      expect(result.params).toEqual([3]);
    });

    it('rewrites open-ended range [* TO b]', () => {
      const result = rewriteLuceneQuery('csat:[* TO 3]', SqlTarget.Postgres);
      expect(result.where).toBe('((a.csat <= $1))');
      expect(result.params).toEqual([3]);
    });

    it('throws on enum names in range expressions', () => {
      // Enum names in ranges are rejected because numeric ordering is arbitrary/internal
      // Users should use OR syntax instead: status:Active OR status:Failed
      expect(() => rewriteLuceneQuery('status:[Active TO Failed]', SqlTarget.Postgres)).toThrow(
        'Enum names not supported in range expressions. Use numeric values or OR syntax (e.g., status:Active OR status:Failed)',
      );
    });
  });

  describe('Wildcards', () => {
    it('rewrites suffix wildcard', () => {
      const result = rewriteLuceneQuery('agent_name:support*', SqlTarget.Postgres);
      expect(result.where).toBe('((c.agent_name ILIKE $1))');
      expect(result.params).toEqual(['support%']);
    });

    it('rewrites prefix wildcard', () => {
      const result = rewriteLuceneQuery('agent_name:*bot', SqlTarget.Postgres);
      expect(result.where).toBe('((c.agent_name ILIKE $1))');
      expect(result.params).toEqual(['%bot']);
    });

    it('rewrites both wildcards', () => {
      const result = rewriteLuceneQuery('agent_name:*support*', SqlTarget.Postgres);
      expect(result.where).toBe('((c.agent_name ILIKE $1))');
      expect(result.params).toEqual(['%support%']);
    });

    it('rewrites prefix wildcard on implicit field', () => {
      const result = rewriteLuceneQuery('*error', SqlTarget.Postgres);
      expect(result.where).toBe('((a.summary ILIKE $1))');
      expect(result.params).toEqual(['%error']);
    });

    it('rewrites suffix wildcard on implicit field', () => {
      const result = rewriteLuceneQuery('error*', SqlTarget.Postgres);
      expect(result.where).toBe('((a.summary ILIKE $1))');
      expect(result.params).toEqual(['error%']);
    });
  });

  describe('Existence Check', () => {
    it('rewrites field:* to IS NOT NULL', () => {
      const result = rewriteLuceneQuery('transfer_to:*', SqlTarget.Postgres);
      expect(result.where).toBe("((c.transfer_to IS NOT NULL AND c.transfer_to != ''))");
      expect(result.params).toEqual([]);
    });

    it('rewrites -field:* to IS NULL', () => {
      const result = rewriteLuceneQuery('-transfer_to:*', SqlTarget.Postgres);
      expect(result.where).toBe("((c.transfer_to IS NULL OR c.transfer_to = ''))");
      expect(result.params).toEqual([]);
    });

    it('rewrites boolean field:* without empty string check', () => {
      const result = rewriteLuceneQuery('is_outbound:*', SqlTarget.Postgres);
      expect(result.where).toBe('((c.is_outbound IS NOT NULL))');
      expect(result.params).toEqual([]);
    });

    it('rewrites -boolean field:* without empty string check', () => {
      const result = rewriteLuceneQuery('-is_outbound:*', SqlTarget.Postgres);
      expect(result.where).toBe('((c.is_outbound IS NULL))');
      expect(result.params).toEqual([]);
    });

    it('rewrites number field:* without empty string check', () => {
      const result = rewriteLuceneQuery('call_duration_ms:*', SqlTarget.Postgres);
      expect(result.where).toBe('((c.call_duration_ms IS NOT NULL))');
      expect(result.params).toEqual([]);
    });
  });

  describe('Grouping', () => {
    it('rewrites parenthesized expression', () => {
      const result = rewriteLuceneQuery('(status:1 OR status:2)', SqlTarget.Postgres);
      expect(result.where).toBe('(((c.status = $1) OR (c.status = $2)))');
      expect(result.params).toEqual([1, 2]);
    });

    it('rewrites field group like status:(1 OR 2)', () => {
      const result = rewriteLuceneQuery('status:(1 OR 2)', SqlTarget.Postgres);
      expect(result.where).toBe('(((c.status = $1) OR (c.status = $2)))');
      expect(result.params).toEqual([1, 2]);
    });

    it('rewrites field group with range expression', () => {
      const result = rewriteLuceneQuery('status:([1 TO 3])', SqlTarget.Postgres);
      expect(result.where).toBe('(((c.status BETWEEN $1 AND $2)))');
      expect(result.params).toEqual([1, 3]);
    });

    it('rewrites field group with multiple ranges', () => {
      const result = rewriteLuceneQuery('status:([1 TO 2] OR [4 TO 5])', SqlTarget.Postgres);
      expect(result.where).toBe('(((c.status BETWEEN $1 AND $2) OR (c.status BETWEEN $3 AND $4)))');
      expect(result.params).toEqual([1, 2, 4, 5]);
    });

    it('rewrites field group with mixed terms and ranges', () => {
      const result = rewriteLuceneQuery('status:(1 OR [3 TO 5])', SqlTarget.Postgres);
      expect(result.where).toBe('(((c.status = $1) OR (c.status BETWEEN $2 AND $3)))');
      expect(result.params).toEqual([1, 3, 5]);
    });

    it('rewrites negated field group with range', () => {
      const result = rewriteLuceneQuery('-status:([1 TO 3])', SqlTarget.Postgres);
      expect(result.where).toBe('((NOT ((c.status BETWEEN $1 AND $2))))');
      expect(result.params).toEqual([1, 3]);
    });

    it('rewrites bare term in parentheses', () => {
      const result = rewriteLuceneQuery('(error)', SqlTarget.Postgres);
      expect(result.where).toBe('(((a.summary ILIKE $1)))');
      expect(result.params).toEqual(['%error%']);
    });

    it('rewrites multiple bare terms in parentheses with implicit AND', () => {
      const result = rewriteLuceneQuery('(error timeout)', SqlTarget.Postgres);
      expect(result.where).toBe('(((a.summary ILIKE $1) AND (a.summary ILIKE $2)))');
      expect(result.params).toEqual(['%error%', '%timeout%']);
    });

    it('rewrites quoted phrase in parentheses', () => {
      const result = rewriteLuceneQuery('("connection failed")', SqlTarget.Postgres);
      expect(result.where).toBe('(((a.summary ILIKE $1)))');
      expect(result.params).toEqual(['%connection failed%']);
    });

    it('resets field scope after a field group closes', () => {
      const result = rewriteLuceneQuery('agent_name:(support) error', SqlTarget.Postgres);
      expect(result.where).toBe('(((c.agent_name ILIKE $1)) AND (a.summary ILIKE $2))');
      expect(result.params).toEqual(['%support%', '%error%']);
      expect(result.tables.has('conversations')).toBe(true);
      expect(result.tables.has('analyses')).toBe(true);
    });

    it('handles explicit field inside a field group without overriding', () => {
      const result = rewriteLuceneQuery(
        'summary:(error AND agent_name:support)',
        SqlTarget.Postgres,
      );
      expect(result.where).toBe('(((a.summary ILIKE $1) AND (c.agent_name ILIKE $2)))');
      expect(result.params).toEqual(['%error%', '%support%']);
      expect(result.tables.has('conversations')).toBe(true);
      expect(result.tables.has('analyses')).toBe(true);
    });

    it('handles nested field groups without outer field overriding inner scope', () => {
      // Inner agent_name:(support OR legacy) should use agent_name, not summary
      const result = rewriteLuceneQuery(
        'summary:(error AND agent_name:(support OR legacy))',
        SqlTarget.Postgres,
      );
      expect(result.where).toBe(
        '(((a.summary ILIKE $1) AND ((c.agent_name ILIKE $2) OR (c.agent_name ILIKE $3))))',
      );
      expect(result.params).toEqual(['%error%', '%support%', '%legacy%']);
    });

    it('treats quoted term in field group as exact match (same as direct)', () => {
      const directResult = rewriteLuceneQuery('agent_name:"Support Bot"', SqlTarget.Postgres);
      const groupResult = rewriteLuceneQuery('agent_name:("Support Bot")', SqlTarget.Postgres);
      expect(directResult.where).toBe('((c.agent_name = $1))');
      expect(directResult.params).toEqual(['Support Bot']);
      // Field group adds an extra level of parentheses but same semantics
      expect(groupResult.where).toBe('(((c.agent_name = $1)))');
      expect(groupResult.params).toEqual(['Support Bot']);
    });
  });

  describe('Wildcards in Field Groups', () => {
    it('rewrites prefix wildcard inside field group', () => {
      const result = rewriteLuceneQuery('agent_name:(*bot)', SqlTarget.Postgres);
      expect(result.where).toBe('(((c.agent_name ILIKE $1)))');
      expect(result.params).toEqual(['%bot']);
    });

    it('rewrites suffix wildcard inside field group', () => {
      const result = rewriteLuceneQuery('agent_name:(support*)', SqlTarget.Postgres);
      expect(result.where).toBe('(((c.agent_name ILIKE $1)))');
      expect(result.params).toEqual(['support%']);
    });

    it('rewrites both wildcards inside field group', () => {
      const result = rewriteLuceneQuery('agent_name:(*support*)', SqlTarget.Postgres);
      expect(result.where).toBe('(((c.agent_name ILIKE $1)))');
      expect(result.params).toEqual(['%support%']);
    });
  });

  describe('Array Fields', () => {
    it('rewrites array containment check', () => {
      const result = rewriteLuceneQuery('tags:"billing"', SqlTarget.Postgres);
      expect(result.where).toBe('(($1 = ANY(a.tags)))');
      expect(result.params).toEqual(['billing']);
    });

    it('rewrites array search', () => {
      const result = rewriteLuceneQuery('tags:billing', SqlTarget.Postgres);
      expect(result.where).toBe("((array_to_string(a.tags, ' ') ILIKE $1))");
      expect(result.params).toEqual(['%billing%']);
    });

    it('rewrites array existence check with empty array comparison', () => {
      const result = rewriteLuceneQuery('tags:*', SqlTarget.Postgres);
      expect(result.where).toBe("((a.tags IS NOT NULL AND a.tags != '{}'))");
      expect(result.params).toEqual([]);
    });

    it('rewrites negated array existence check with empty array comparison', () => {
      const result = rewriteLuceneQuery('-tags:*', SqlTarget.Postgres);
      expect(result.where).toBe("((a.tags IS NULL OR a.tags = '{}'))");
      expect(result.params).toEqual([]);
    });

    it('rewrites array suffix wildcard search', () => {
      const result = rewriteLuceneQuery('tags:billing*', SqlTarget.Postgres);
      expect(result.where).toBe("((array_to_string(a.tags, ' ') ILIKE $1))");
      expect(result.params).toEqual(['billing%']);
    });

    it('rewrites array prefix wildcard search', () => {
      const result = rewriteLuceneQuery('tags:*support', SqlTarget.Postgres);
      expect(result.where).toBe("((array_to_string(a.tags, ' ') ILIKE $1))");
      expect(result.params).toEqual(['%support']);
    });
  });

  describe('Options', () => {
    it('adds date range condition', () => {
      const start = new Date('2024-01-01T00:00:00Z');
      const end = new Date('2024-01-31T23:59:59Z');
      const result = rewriteLuceneQuery('status:1', SqlTarget.Postgres, {
        dateRange: { start, end },
      });
      expect(result.where).toBe('((c.status = $1)) AND (c.created_at BETWEEN $2 AND $3)');
      expect(result.params).toEqual([1, start, end]);
    });
  });

  describe('Empty Query', () => {
    it('returns 1=1 for empty query', () => {
      const result = rewriteLuceneQuery('', SqlTarget.Postgres);
      expect(result.where).toBe('1=1');
      expect(result.params).toEqual([]);
    });

    it('returns 1=1 for whitespace-only query', () => {
      const result = rewriteLuceneQuery('   ', SqlTarget.Postgres);
      expect(result.where).toBe('1=1');
      expect(result.params).toEqual([]);
    });

    it('still applies date range for empty query', () => {
      const start = new Date('2024-01-01T00:00:00Z');
      const end = new Date('2024-01-31T23:59:59Z');
      const result = rewriteLuceneQuery('', SqlTarget.Postgres, {
        dateRange: { start, end },
      });
      expect(result.where).toBe('(c.created_at BETWEEN $1 AND $2)');
      expect(result.params).toEqual([start, end]);
    });
  });

  describe('URL Encoding Workaround', () => {
    it('handles http:// URLs in quoted strings', () => {
      const result = rewriteLuceneQuery('summary:"http://example.com"', SqlTarget.Postgres);
      expect(result.where).toBe('((a.summary = $1))');
      expect(result.params).toEqual(['http://example.com']);
    });

    it('handles https:// URLs in quoted strings', () => {
      const result = rewriteLuceneQuery(
        'summary:"https://example.com/path?query=1"',
        SqlTarget.Postgres,
      );
      expect(result.where).toBe('((a.summary = $1))');
      expect(result.params).toEqual(['https://example.com/path?query=1']);
    });

    // Note: Unquoted URLs with :// still fail to parse due to the // being
    // interpreted as regex delimiters. Users should quote URLs.
  });

  describe('Custom Fields', () => {
    // Custom fields use JOINs instead of EXISTS subqueries for better pagination performance.
    // Each custom field condition gets its own JOIN with alias cf0, cf1, etc.
    // The query-builder generates the JOINs based on customFieldJoinCount.

    it('rewrites custom field existence check', () => {
      const result = rewriteLuceneQuery('cf.priority:*', SqlTarget.Postgres);
      expect(result.where).toBe('((cf0.field_name = $1))');
      expect(result.params).toEqual(['priority']);
      expect(result.tables.has('custom_fields')).toBe(true);
      expect(result.customFieldJoinCount).toBe(1);
    });

    it('rewrites negated custom field existence check', () => {
      const result = rewriteLuceneQuery('-cf.priority:*', SqlTarget.Postgres);
      expect(result.where).toBe('((cf0.field_name IS NULL OR cf0.field_name != $1))');
      expect(result.params).toEqual(['priority']);
      expect(result.customFieldJoinCount).toBe(1);
    });

    // TODO: Fix negated custom field existence - current SQL is incorrect
    // The condition `field_name IS NULL OR field_name != 'priority'` incorrectly matches
    // conversations with multiple custom fields because any row with a different field_name
    // (e.g., 'category') satisfies `!= 'priority'`. Need to either:
    // 1. Include field_name in JOIN condition: ON ... AND cf.field_name = 'priority'
    // 2. Use NOT EXISTS subquery
    it.skip('negated custom field existence should not match conversations with the field', () => {
      // This test documents the bug: -cf.priority:* should exclude conversations
      // that HAVE a priority field, but currently it incorrectly includes them
      // if they also have other custom fields
      const result = rewriteLuceneQuery('-cf.priority:*', SqlTarget.Postgres);
      // The correct behavior would generate SQL that properly excludes
      // conversations with a 'priority' custom field, regardless of other fields
      expect(result.where).not.toContain('!=');
    });

    it('rewrites custom field exact match with quoted string', () => {
      const result = rewriteLuceneQuery('cf.region:"North America"', SqlTarget.Postgres);
      expect(result.where).toBe('((cf0.field_name = $1 AND cf0.string_val = $2))');
      expect(result.params).toEqual(['region', 'North America']);
      expect(result.customFieldJoinCount).toBe(1);
    });

    it('rewrites custom field string search', () => {
      const result = rewriteLuceneQuery('cf.region:america', SqlTarget.Postgres);
      expect(result.where).toBe('((cf0.field_name = $1 AND cf0.string_val ILIKE $2))');
      expect(result.params).toEqual(['region', '%america%']);
      expect(result.customFieldJoinCount).toBe(1);
    });

    it('rewrites custom field numeric value with type inference', () => {
      const result = rewriteLuceneQuery('cf.score:85', SqlTarget.Postgres);
      expect(result.where).toBe('((cf0.field_name = $1 AND cf0.number_val = $2))');
      expect(result.params).toEqual(['score', 85]);
      expect(result.customFieldJoinCount).toBe(1);
    });

    it('rewrites custom field boolean value with type inference', () => {
      const result = rewriteLuceneQuery('cf.is_vip:true', SqlTarget.Postgres);
      expect(result.where).toBe('((cf0.field_name = $1 AND cf0.boolean_val = $2))');
      expect(result.params).toEqual(['is_vip', true]);
      expect(result.customFieldJoinCount).toBe(1);
    });

    it('rewrites custom field comparison', () => {
      const result = rewriteLuceneQuery('cf.score:>=80', SqlTarget.Postgres);
      expect(result.where).toBe('((cf0.field_name = $1 AND cf0.number_val >= $2))');
      expect(result.params).toEqual(['score', 80]);
      expect(result.customFieldJoinCount).toBe(1);
    });

    it('rewrites custom field range', () => {
      const result = rewriteLuceneQuery('cf.score:[50 TO 100]', SqlTarget.Postgres);
      expect(result.where).toBe('((cf0.field_name = $1 AND cf0.number_val BETWEEN $2 AND $3))');
      expect(result.params).toEqual(['score', 50, 100]);
      expect(result.customFieldJoinCount).toBe(1);
    });

    it('rewrites negated custom field range with NOT only on value', () => {
      // Regression: NOT must wrap only the value condition, not the field_name match
      // Otherwise De Morgan's law causes other custom field rows to match
      const result = rewriteLuceneQuery('-cf.score:[50 TO 100]', SqlTarget.Postgres);
      expect(result.where).toBe(
        '((cf0.field_name = $1 AND NOT (cf0.number_val BETWEEN $2 AND $3)))',
      );
      expect(result.params).toEqual(['score', 50, 100]);
      expect(result.customFieldJoinCount).toBe(1);
    });

    it('rewrites custom field wildcard search', () => {
      const result = rewriteLuceneQuery('cf.category:billing*', SqlTarget.Postgres);
      expect(result.where).toBe('((cf0.field_name = $1 AND cf0.string_val ILIKE $2))');
      expect(result.params).toEqual(['category', 'billing%']);
      expect(result.customFieldJoinCount).toBe(1);
    });

    it('throws on wildcard with numeric custom field value', () => {
      // Wildcards don't make sense for numeric values
      expect(() => rewriteLuceneQuery('cf.score:85*', SqlTarget.Postgres)).toThrow(
        'Wildcards not supported for numeric custom field values',
      );
    });

    it('throws on wildcard with boolean custom field value', () => {
      // Wildcards don't make sense for boolean values
      expect(() => rewriteLuceneQuery('cf.active:true*', SqlTarget.Postgres)).toThrow(
        'Wildcards not supported for boolean custom field values',
      );
    });

    it('uses separate aliases for different custom fields', () => {
      const result = rewriteLuceneQuery('cf.priority:high AND cf.region:us', SqlTarget.Postgres);
      expect(result.where).toBe(
        '((cf0.field_name = $1 AND cf0.string_val ILIKE $2) AND (cf1.field_name = $3 AND cf1.string_val ILIKE $4))',
      );
      expect(result.params).toEqual(['priority', '%high%', 'region', '%us%']);
      expect(result.customFieldJoinCount).toBe(2);
    });

    it('reuses alias when same custom field appears multiple times across query', () => {
      // Same field (priority) used in separate conditions should reuse cf0
      const result = rewriteLuceneQuery(
        'cf.priority:high OR cf.region:us OR cf.priority:critical',
        SqlTarget.Postgres,
      );
      expect(result.where).toBe(
        '((cf0.field_name = $1 AND cf0.string_val ILIKE $2) OR (cf1.field_name = $3 AND cf1.string_val ILIKE $4) OR (cf0.field_name = $5 AND cf0.string_val ILIKE $6))',
      );
      expect(result.params).toEqual([
        'priority',
        '%high%',
        'region',
        '%us%',
        'priority',
        '%critical%',
      ]);
      // Only 2 JOINs needed: cf0 for priority, cf1 for region
      expect(result.customFieldJoinCount).toBe(2);
    });

    it('correctly parameterizes mixed custom and regular fields', () => {
      const result = rewriteLuceneQuery(
        'status:Active AND cf.priority:high AND summary:billing',
        SqlTarget.Postgres,
      );
      // Params should be in order: status enum value, cf field name, cf value, summary pattern
      expect(result.where).toBe(
        '((c.status = $1) AND (cf0.field_name = $2 AND cf0.string_val ILIKE $3) AND (a.summary ILIKE $4))',
      );
      expect(result.params).toEqual([1, 'priority', '%high%', '%billing%']);
      expect(result.customFieldJoinCount).toBe(1);
      expect(result.tables.has('conversations')).toBe(true);
      expect(result.tables.has('analyses')).toBe(true);
      expect(result.tables.has('custom_fields')).toBe(true);
    });

    it('throws on invalid numeric value in comparison', () => {
      expect(() => rewriteLuceneQuery('cf.score:>=asdf', SqlTarget.Postgres)).toThrow(
        "Invalid numeric value 'asdf' for comparison on custom field 'cf.score'",
      );
    });

    it('throws on invalid numeric value in comparison with <', () => {
      expect(() => rewriteLuceneQuery('cf.score:<notanumber', SqlTarget.Postgres)).toThrow(
        "Invalid numeric value 'notanumber' for comparison on custom field 'cf.score'",
      );
    });

    it('throws on invalid numeric value in range minimum', () => {
      expect(() => rewriteLuceneQuery('cf.score:[abc TO 100]', SqlTarget.Postgres)).toThrow(
        "Invalid numeric value 'abc' for range minimum on custom field 'cf.score'",
      );
    });

    it('throws on invalid numeric value in range maximum', () => {
      expect(() => rewriteLuceneQuery('cf.score:[50 TO xyz]', SqlTarget.Postgres)).toThrow(
        "Invalid numeric value 'xyz' for range maximum on custom field 'cf.score'",
      );
    });

    it('allows wildcard in range bounds', () => {
      const result = rewriteLuceneQuery('cf.score:[* TO 100]', SqlTarget.Postgres);
      expect(result.where).toBe('((cf0.field_name = $1 AND cf0.number_val <= $2))');
      expect(result.params).toEqual(['score', 100]);
      expect(result.customFieldJoinCount).toBe(1);
    });

    it('rewrites custom field group with OR (reuses alias to prevent Cartesian product)', () => {
      const result = rewriteLuceneQuery('cf.priority:(high OR low)', SqlTarget.Postgres);
      // Same field reuses alias cf0 to avoid N² row multiplication
      expect(result.where).toBe(
        '(((cf0.field_name = $1 AND cf0.string_val ILIKE $2) OR (cf0.field_name = $3 AND cf0.string_val ILIKE $4)))',
      );
      expect(result.params).toEqual(['priority', '%high%', 'priority', '%low%']);
      expect(result.customFieldJoinCount).toBe(1);
    });

    it('rewrites custom field group with implicit AND (reuses alias)', () => {
      const result = rewriteLuceneQuery('cf.tags:(billing support)', SqlTarget.Postgres);
      expect(result.where).toBe(
        '(((cf0.field_name = $1 AND cf0.string_val ILIKE $2) AND (cf0.field_name = $3 AND cf0.string_val ILIKE $4)))',
      );
      expect(result.params).toEqual(['tags', '%billing%', 'tags', '%support%']);
      expect(result.customFieldJoinCount).toBe(1);
    });

    it('rewrites custom field group with explicit AND (reuses alias)', () => {
      const result = rewriteLuceneQuery('cf.tags:(billing AND support)', SqlTarget.Postgres);
      expect(result.where).toBe(
        '(((cf0.field_name = $1 AND cf0.string_val ILIKE $2) AND (cf0.field_name = $3 AND cf0.string_val ILIKE $4)))',
      );
      expect(result.params).toEqual(['tags', '%billing%', 'tags', '%support%']);
      expect(result.customFieldJoinCount).toBe(1);
    });

    // Known limitation: AND on the same custom field with multi-valued data doesn't work.
    // The reused alias requires a single row to match both conditions simultaneously,
    // which is impossible if values are stored as separate rows (e.g., tag1, tag2).
    // This is a tradeoff to prevent Cartesian product duplicates with OR queries.
    // Workaround: Use separate conditions: cf.tags:billing AND cf.tags:support
    it.skip('custom field AND with multi-valued fields requires separate aliases', () => {
      // cf.tags:(billing AND support) reuses cf0, so both conditions check the same row.
      // If 'billing' and 'support' are separate rows, no single row satisfies both.
      // For multi-valued AND, use: cf.tags:billing AND cf.tags:support (gets cf0 and cf1)
      const result = rewriteLuceneQuery('cf.tags:billing AND cf.tags:support', SqlTarget.Postgres);
      expect(result.customFieldJoinCount).toBe(2); // Different fields get different aliases
    });

    it('rewrites negated custom field group (reuses alias)', () => {
      const result = rewriteLuceneQuery('-cf.priority:(high OR low)', SqlTarget.Postgres);
      expect(result.where).toBe(
        '((NOT ((cf0.field_name = $1 AND cf0.string_val ILIKE $2) OR (cf0.field_name = $3 AND cf0.string_val ILIKE $4))))',
      );
      expect(result.params).toEqual(['priority', '%high%', 'priority', '%low%']);
      expect(result.customFieldJoinCount).toBe(1);
    });

    it('rewrites custom field group with ranges (reuses alias)', () => {
      const result = rewriteLuceneQuery('cf.score:([1 TO 5] OR [10 TO 20])', SqlTarget.Postgres);
      expect(result.where).toBe(
        '(((cf0.field_name = $1 AND cf0.number_val BETWEEN $2 AND $3) OR (cf0.field_name = $4 AND cf0.number_val BETWEEN $5 AND $6)))',
      );
      expect(result.params).toEqual(['score', 1, 5, 'score', 10, 20]);
      expect(result.customFieldJoinCount).toBe(1);
    });

    it('rewrites custom field group with mixed terms and quoted values (reuses alias)', () => {
      const result = rewriteLuceneQuery(
        'cf.category:(billing OR "exact match")',
        SqlTarget.Postgres,
      );
      expect(result.where).toBe(
        '(((cf0.field_name = $1 AND cf0.string_val ILIKE $2) OR (cf0.field_name = $3 AND cf0.string_val = $4)))',
      );
      expect(result.params).toEqual(['category', '%billing%', 'category', 'exact match']);
      expect(result.customFieldJoinCount).toBe(1);
    });

    it('preserves customFieldJoinCount when custom field is inside regular field group', () => {
      // Regression test: context spread was losing customFieldJoinCount updates
      const result = rewriteLuceneQuery('summary:(error AND cf.priority:high)', SqlTarget.Postgres);
      expect(result.customFieldJoinCount).toBe(1);
      expect(result.where).toContain('cf0.field_name');
    });
  });

  describe('Field Scope and Context', () => {
    it('only applies field scope to the field term, bare terms use implicit column', () => {
      const result = rewriteLuceneQuery('agent_name:support error timeout', SqlTarget.Postgres);
      expect(result.where).toBe(
        '((c.agent_name ILIKE $1) AND (a.summary ILIKE $2) AND (a.summary ILIKE $3))',
      );
      expect(result.params).toEqual(['%support%', '%error%', '%timeout%']);
      expect(result.tables.has('conversations')).toBe(true);
      expect(result.tables.has('analyses')).toBe(true);
    });

    it('maintains correct field scope when bare terms surround a field term', () => {
      const result = rewriteLuceneQuery('error agent_name:support timeout', SqlTarget.Postgres);
      expect(result.where).toBe(
        '((a.summary ILIKE $1) AND (c.agent_name ILIKE $2) AND (a.summary ILIKE $3))',
      );
      expect(result.params).toEqual(['%error%', '%support%', '%timeout%']);
    });
  });

  describe('Error Handling', () => {
    it('throws on regex', () => {
      expect(() => rewriteLuceneQuery('summary:/error.*/', SqlTarget.Postgres)).toThrow(
        'Regex search is not supported',
      );
    });

    it('throws on malformed Lucene query', () => {
      expect(() => rewriteLuceneQuery('status:[1 TO', SqlTarget.Postgres)).toThrow(
        'Invalid Lucene query',
      );
    });

    it('throws on ClickHouse target (not yet implemented)', () => {
      expect(() => rewriteLuceneQuery('status:1', SqlTarget.Clickhouse)).toThrow(
        'ClickHouse target not yet implemented',
      );
    });

    it('throws on invalid numeric value in field comparison', () => {
      expect(() => rewriteLuceneQuery('call_duration_ms:>=asdf', SqlTarget.Postgres)).toThrow(
        "Invalid numeric value 'asdf' for comparison on 'c.call_duration_ms'",
      );
    });

    it('throws on empty numeric value in field comparison', () => {
      // Regression: Number('') returns 0, so empty values must be explicitly rejected
      expect(() => rewriteLuceneQuery('call_duration_ms:>=', SqlTarget.Postgres)).toThrow(
        "Invalid numeric value '' for comparison on 'c.call_duration_ms'",
      );
    });

    it('throws on invalid numeric value in field range', () => {
      expect(() => rewriteLuceneQuery('csat:[bad TO 5]', SqlTarget.Postgres)).toThrow(
        "Invalid numeric value 'bad' for range minimum on 'a.csat'",
      );
    });

    it('throws on invalid boolean value in field comparison', () => {
      expect(() => rewriteLuceneQuery('is_outbound:>=maybe', SqlTarget.Postgres)).toThrow(
        "Invalid boolean value 'maybe' for comparison on 'c.is_outbound'",
      );
    });

    it('throws on invalid numeric value in equality check', () => {
      // status is a number type - "hello" is not a valid number or enum name
      expect(() => rewriteLuceneQuery('status:hello', SqlTarget.Postgres)).toThrow(
        "Invalid numeric value 'hello'",
      );
    });

    it('throws on invalid boolean value in equality check', () => {
      // is_outbound is a boolean type - "maybe" is not a valid boolean
      expect(() => rewriteLuceneQuery('is_outbound:maybe', SqlTarget.Postgres)).toThrow(
        "Invalid boolean value 'maybe'",
      );
    });
  });
});
