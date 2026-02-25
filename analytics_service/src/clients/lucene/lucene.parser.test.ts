import { describe, it, expect } from 'vitest';
import { parse } from './lucene.parser.js';

describe('Lucene Parser', () => {
  describe('Basic Terms', () => {
    it('parses a single unquoted term', () => {
      const result = parse('foo');
      expect(result).toHaveProperty('left');
      expect(result).toHaveProperty('left.field', '<implicit>');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('left.quoted', false);
      expect(result).toHaveProperty('left.regex', false);
    });

    it('parses a quoted term', () => {
      const result = parse('"foo bar"');
      expect(result).toHaveProperty('left.field', '<implicit>');
      expect(result).toHaveProperty('left.term', 'foo bar');
      expect(result).toHaveProperty('left.quoted', true);
      expect(result).toHaveProperty('left.regex', false);
    });

    it('parses multiple words as implicit AND', () => {
      const result = parse('foo bar');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('operator', '<implicit>');
      expect(result).toHaveProperty('right.term', 'bar');
    });
  });

  describe('Field Expressions', () => {
    it('parses a named field', () => {
      const result = parse('title:foo');
      expect(result).toHaveProperty('left.field', 'title');
      expect(result).toHaveProperty('left.term', 'foo');
    });

    it('parses a named field with quoted value', () => {
      const result = parse('title:"hello world"');
      expect(result).toHaveProperty('left.field', 'title');
      expect(result).toHaveProperty('left.term', 'hello world');
      expect(result).toHaveProperty('left.quoted', true);
    });

    it('parses field with location information', () => {
      const result = parse('title:foo');
      expect(result).toHaveProperty('left.fieldLocation');
      expect(result).toHaveProperty('left.fieldLocation.start.offset', 0);
    });
  });

  describe('Boolean Operators', () => {
    it('parses AND operator', () => {
      const result = parse('foo AND bar');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('operator', 'AND');
      expect(result).toHaveProperty('right.term', 'bar');
    });

    it('parses OR operator', () => {
      const result = parse('foo OR bar');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('operator', 'OR');
      expect(result).toHaveProperty('right.term', 'bar');
    });

    it('parses NOT operator', () => {
      const result = parse('foo NOT bar');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('operator', 'NOT');
      expect(result).toHaveProperty('right.term', 'bar');
    });

    it('parses AND NOT operator', () => {
      const result = parse('foo AND NOT bar');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('operator', 'AND NOT');
      expect(result).toHaveProperty('right.term', 'bar');
    });

    it('parses OR NOT operator', () => {
      const result = parse('foo OR NOT bar');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('operator', 'OR NOT');
      expect(result).toHaveProperty('right.term', 'bar');
    });

    it('parses && operator', () => {
      const result = parse('foo && bar');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('operator', '&&');
      expect(result).toHaveProperty('right.term', 'bar');
    });

    it('parses || operator', () => {
      const result = parse('foo || bar');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('operator', '||');
      expect(result).toHaveProperty('right.term', 'bar');
    });
  });

  describe('Prefix Operators', () => {
    it('parses + prefix', () => {
      const result = parse('+foo');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('left.prefix', '+');
    });

    it('parses - prefix', () => {
      const result = parse('-foo');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('left.prefix', '-');
    });

    it('parses ! prefix', () => {
      const result = parse('!foo');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('left.prefix', '!');
    });
  });

  describe('Range Expressions', () => {
    it('parses inclusive range', () => {
      const result = parse('[1 TO 5]');
      expect(result).toHaveProperty('left.termMin', '1');
      expect(result).toHaveProperty('left.termMax', '5');
      expect(result).toHaveProperty('left.inclusive', 'both');
    });

    it('parses exclusive range', () => {
      const result = parse('{1 TO 5}');
      expect(result).toHaveProperty('left.termMin', '1');
      expect(result).toHaveProperty('left.termMax', '5');
      expect(result).toHaveProperty('left.inclusive', 'none');
    });

    it('parses left-inclusive range', () => {
      const result = parse('[1 TO 5}');
      expect(result).toHaveProperty('left.termMin', '1');
      expect(result).toHaveProperty('left.termMax', '5');
      expect(result).toHaveProperty('left.inclusive', 'left');
    });

    it('parses right-inclusive range', () => {
      const result = parse('{1 TO 5]');
      expect(result).toHaveProperty('left.termMin', '1');
      expect(result).toHaveProperty('left.termMax', '5');
      expect(result).toHaveProperty('left.inclusive', 'right');
    });

    it('parses field with range', () => {
      const result = parse('age:[18 TO 65]');
      expect(result).toHaveProperty('left.field', 'age');
      expect(result).toHaveProperty('left.termMin', '18');
      expect(result).toHaveProperty('left.termMax', '65');
      expect(result).toHaveProperty('left.inclusive', 'both');
    });

    it('parses date range', () => {
      const result = parse('date:[2023-01-01 TO 2023-12-31]');
      expect(result).toHaveProperty('left.field', 'date');
      expect(result).toHaveProperty('left.termMin', '2023-01-01');
      expect(result).toHaveProperty('left.termMax', '2023-12-31');
    });

    it('parses wildcard range with *', () => {
      const result = parse('count:[10 TO *]');
      expect(result).toHaveProperty('left.termMin', '10');
      expect(result).toHaveProperty('left.termMax', '*');
    });
  });

  describe('Regex Expressions', () => {
    it('parses simple regex', () => {
      const result = parse('/foo.*/');
      expect(result).toHaveProperty('left.term', 'foo.*');
      expect(result).toHaveProperty('left.regex', true);
      expect(result).toHaveProperty('left.quoted', false);
    });

    it('parses regex with character classes', () => {
      const result = parse('/^f?o[1-5]o/');
      expect(result).toHaveProperty('left.term', '^f?o[1-5]o');
      expect(result).toHaveProperty('left.regex', true);
    });

    it('parses field with regex', () => {
      const result = parse('name:/john.*/');
      expect(result).toHaveProperty('left.field', 'name');
      expect(result).toHaveProperty('left.term', 'john.*');
      expect(result).toHaveProperty('left.regex', true);
    });

    it('parses regex with prefix operator', () => {
      const result = parse('+/foo.*/');
      expect(result).toHaveProperty('left.term', 'foo.*');
      expect(result).toHaveProperty('left.regex', true);
      expect(result).toHaveProperty('left.prefix', '+');
    });
  });

  describe('Modifiers', () => {
    it('parses boost modifier on term', () => {
      const result = parse('foo^5');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('left.boost', 5);
    });

    it('parses boost modifier on quoted term', () => {
      const result = parse('"foo bar"^2');
      expect(result).toHaveProperty('left.term', 'foo bar');
      expect(result).toHaveProperty('left.boost', 2);
    });

    it('parses decimal boost', () => {
      const result = parse('foo^0.5');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('left.boost', 0.5);
    });

    it('parses fuzzy modifier', () => {
      const result = parse('foo~');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('left.similarity', 0.5);
    });

    it('parses fuzzy modifier with value', () => {
      const result = parse('foo~0.8');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('left.similarity', 0.8);
    });

    it('parses proximity search', () => {
      const result = parse('"foo bar"~5');
      expect(result).toHaveProperty('left.term', 'foo bar');
      expect(result).toHaveProperty('left.proximity', 5);
    });
  });

  describe('Grouping', () => {
    it('parses parenthesized expression', () => {
      const result = parse('(foo OR bar)');
      expect(result).toHaveProperty('left.parenthesized', true);
      expect(result).toHaveProperty('left.left.term', 'foo');
      expect(result).toHaveProperty('left.operator', 'OR');
      expect(result).toHaveProperty('left.right.term', 'bar');
    });

    it('parses nested parentheses', () => {
      const result = parse('(foo AND (bar OR baz))');
      expect(result).toHaveProperty('left.parenthesized', true);
      expect(result).toHaveProperty('left.left.term', 'foo');
      expect(result).toHaveProperty('left.operator', 'AND');
      expect(result).toHaveProperty('left.right.parenthesized', true);
    });

    it('parses field group', () => {
      const result = parse('title:(foo OR bar)');
      expect(result).toHaveProperty('left.field', 'title');
      expect(result).toHaveProperty('left.left.term', 'foo');
      expect(result).toHaveProperty('left.operator', 'OR');
      expect(result).toHaveProperty('left.right.term', 'bar');
    });
  });

  describe('Escape Sequences', () => {
    it('parses escaped colon', () => {
      const result = parse('foo\\:bar');
      expect(result).toHaveProperty('left.term', 'foo\\:bar');
    });

    it('parses escaped parentheses', () => {
      const result = parse('foo\\(bar\\)');
      expect(result).toHaveProperty('left.term', 'foo\\(bar\\)');
    });

    it('parses escaped quotes in quoted string', () => {
      const result = parse('"foo\\"bar"');
      expect(result).toHaveProperty('left.term', 'foo\\"bar');
    });

    it('parses escaped special characters', () => {
      const result = parse('foo\\+bar');
      expect(result).toHaveProperty('left.term', 'foo\\+bar');
    });

    it('parses escaped space', () => {
      const result = parse('foo\\ bar');
      expect(result).toHaveProperty('left.term', 'foo\\ bar');
    });
  });

  describe('Wildcards', () => {
    it('parses * wildcard', () => {
      const result = parse('fo*');
      expect(result).toHaveProperty('left.term', 'fo*');
    });

    it('parses ? wildcard', () => {
      const result = parse('f?o');
      expect(result).toHaveProperty('left.term', 'f?o');
    });

    it('parses field with wildcard', () => {
      const result = parse('title:hello*');
      expect(result).toHaveProperty('left.field', 'title');
      expect(result).toHaveProperty('left.term', 'hello*');
    });
  });

  describe('Complex Queries', () => {
    it('parses multi-field query', () => {
      const result = parse('title:foo AND body:bar');
      expect(result).toHaveProperty('left.field', 'title');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('operator', 'AND');
      expect(result).toHaveProperty('right.field', 'body');
      expect(result).toHaveProperty('right.term', 'bar');
    });

    it('parses query with mixed operators', () => {
      const result = parse('foo AND bar OR baz');
      expect(result).toHaveProperty('left.term', 'foo');
      expect(result).toHaveProperty('operator', 'AND');
      expect(result).toHaveProperty('right');
    });

    it('parses complex nested query', () => {
      const result = parse('(status:active OR status:pending) AND created:[2023-01-01 TO *]');
      expect(result).toHaveProperty('left.parenthesized', true);
      expect(result).toHaveProperty('operator', 'AND');
      expect(result).toHaveProperty('right.field', 'created');
      expect(result).toHaveProperty('right.termMin', '2023-01-01');
    });

    // TODO: Fix grammar to handle prefix operators before field expressions.
    // Currently "+title:foo" parses as field: "+title" instead of prefix: "+", field: "title".
    // The field_exp rule should handle prefix_operator_exp before fieldname.
    // See lucene.grammar line 194 and 216.
    it.skip('parses query with multiple modifiers', () => {
      const result = parse('+title:"search query"^2 -status:deleted');
      expect(result).toHaveProperty('left.prefix', '+');
      expect(result).toHaveProperty('left.field', 'title');
      expect(result).toHaveProperty('left.term', 'search query');
      expect(result).toHaveProperty('left.boost', 2);
      expect(result).toHaveProperty('right.prefix', '-');
      expect(result).toHaveProperty('right.field', 'status');
    });
  });

  describe('Edge Cases', () => {
    it('parses empty query', () => {
      const result = parse('');
      expect(result).toEqual({});
    });

    it('parses whitespace-only query', () => {
      const result = parse('   ');
      expect(result).toEqual({});
    });

    it('parses query with leading operator', () => {
      const result = parse('OR foo');
      expect(result).toHaveProperty('start', 'OR');
      expect(result).toHaveProperty('left.term', 'foo');
    });

    it('parses query with trailing spaces', () => {
      const result = parse('foo   ');
      expect(result).toHaveProperty('left.term', 'foo');
    });

    it('parses numbers as terms', () => {
      const result = parse('123');
      expect(result).toHaveProperty('left.term', '123');
    });

    it('parses field with dots', () => {
      const result = parse('user.name:john');
      expect(result).toHaveProperty('left.field', 'user.name');
      expect(result).toHaveProperty('left.term', 'john');
    });

    it('parses term with dots', () => {
      const result = parse('192.168.1.1');
      expect(result).toHaveProperty('left.term', '192.168.1.1');
    });

    it('handles deeply nested expressions', () => {
      const result = parse('((a AND b) OR (c AND d))');
      expect(result).toHaveProperty('left.parenthesized', true);
      expect(result).toHaveProperty('left.left.parenthesized', true);
      expect(result).toHaveProperty('left.right.parenthesized', true);
    });
  });

  describe('Location Information', () => {
    it('provides term location', () => {
      const result = parse('foo');
      expect(result).toHaveProperty('left.termLocation');
      expect(result).toHaveProperty('left.termLocation.start', {
        offset: 0,
        line: 1,
        column: 1,
      });
      expect(result).toHaveProperty('left.termLocation.end', {
        offset: 3,
        line: 1,
        column: 4,
      });
    });

    it('provides field location for named field', () => {
      const result = parse('title:value');
      expect(result).toHaveProperty('left.fieldLocation');
      expect(result).toHaveProperty('left.fieldLocation.start.offset', 0);
      expect(result).toHaveProperty('left.fieldLocation.end.offset', 5);
    });

    it('provides null fieldLocation for implicit field', () => {
      const result = parse('value');
      expect(result).toHaveProperty('left.fieldLocation', null);
    });
  });

  describe('Syntax Errors', () => {
    it('throws on unterminated quote', () => {
      expect(() => parse('"foo')).toThrow();
    });

    it('throws on malformed range with wrong bracket', () => {
      expect(() => parse('foo:[bar TO)')).toThrow();
    });

    it('throws on unclosed parenthesis', () => {
      expect(() => parse('(foo')).toThrow();
    });

    it('throws on incomplete range', () => {
      expect(() => parse('foo:[bar TO')).toThrow();
    });

    it('throws on partial range syntax', () => {
      expect(() => parse('[incomplete')).toThrow();
    });

    it('throws on unterminated quote after valid term', () => {
      expect(() => parse('foo "bar')).toThrow();
    });

    it('throws on malformed range after valid term', () => {
      expect(() => parse('foo [bar TO)')).toThrow();
    });

    it('throws on unclosed paren after valid term', () => {
      expect(() => parse('foo (bar')).toThrow();
    });

    it('throws on unterminated quote after AND', () => {
      expect(() => parse('foo AND "bar')).toThrow();
    });

    it('throws on stray closing parentheses', () => {
      expect(() => parse('foo ))')).toThrow();
    });

    it('throws on stray closing bracket', () => {
      expect(() => parse('foo ]')).toThrow();
    });

    it('throws on input starting with closing parens', () => {
      expect(() => parse(')))')).toThrow();
    });

    it('throws on input starting with closing brackets', () => {
      expect(() => parse(']]')).toThrow();
    });

    it('throws on input starting with colon', () => {
      expect(() => parse(':foo')).toThrow();
    });

    it('throws on lone quote', () => {
      expect(() => parse('"')).toThrow();
    });

    it('throws on whitespace followed by lone quote', () => {
      expect(() => parse('   "')).toThrow();
    });

    it('throws on whitespace followed by closing paren', () => {
      expect(() => parse('   )')).toThrow();
    });

    it('throws on trailing closing brace', () => {
      expect(() => parse('foo }')).toThrow();
    });

    it('throws on trailing opening brace', () => {
      expect(() => parse('foo {')).toThrow();
    });

    it('throws on trailing closing bracket', () => {
      expect(() => parse('foo ]')).toThrow();
    });

    it('throws on trailing closing paren', () => {
      expect(() => parse('foo )')).toThrow();
    });

    it('throws on trailing lone quote', () => {
      expect(() => parse('foo "')).toThrow();
    });
  });

  describe('Valid Term Characters', () => {
    it('treats ! as prefix operator, rest as term', () => {
      const result = parse('foo !!!bar');
      expect(result).toHaveProperty('right.prefix', '!');
      expect(result).toHaveProperty('right.term', '!!bar');
    });

    it('parses @ as valid term character', () => {
      const result = parse('foo@bar.com');
      expect(result).toHaveProperty('left.term', 'foo@bar.com');
    });

    it('parses # as valid term character', () => {
      const result = parse('foo #hashtag');
      expect(result).toHaveProperty('right.term', '#hashtag');
    });

    it('parses % as valid term character', () => {
      const result = parse('100%');
      expect(result).toHaveProperty('left.term', '100%');
    });

    it('parses & as valid term character', () => {
      const result = parse('foo&bar');
      expect(result).toHaveProperty('left.term', 'foo&bar');
    });

    it('parses TO as a regular term (not reserved outside ranges)', () => {
      const result = parse('TO');
      expect(result).toHaveProperty('left.term', 'TO');
    });
  });

  describe('Whitespace Handling', () => {
    it('returns empty object for empty string', () => {
      expect(parse('')).toEqual({});
    });

    it('returns empty object for spaces only', () => {
      expect(parse('   ')).toEqual({});
    });

    it('returns empty object for tabs and newlines', () => {
      expect(parse('\t\n')).toEqual({});
    });

    it('handles mixed whitespace before term', () => {
      const result = parse('  \t\n  foo');
      expect(result).toHaveProperty('left.term', 'foo');
    });
  });

  // Colons are field separators in Lucene syntax, which affects how URLs and
  // port numbers are parsed. This is expected Lucene behavior, not a bug.
  // Consumers that need to support unquoted URLs should preprocess the query
  // to encode colons before parsing (see pipelines/query-rewriter for an example).
  describe('Colon Handling in URLs and Ports', () => {
    it('throws on unquoted http:// URL (colon breaks parsing)', () => {
      expect(() => parse('http://example.com')).toThrow();
    });

    it('throws on unquoted https:// URL (colon breaks parsing)', () => {
      expect(() => parse('https://example.com')).toThrow();
    });

    it('throws when URL appears as field value (second colon breaks parsing)', () => {
      expect(() => parse('url:http://example.com')).toThrow();
    });

    it('interprets localhost:port as field:value (expected Lucene behavior)', () => {
      const result = parse('localhost:3000');
      expect(result).toHaveProperty('left.field', 'localhost');
      expect(result).toHaveProperty('left.term', '3000');
    });

    it('parses quoted URLs correctly', () => {
      const result = parse('"http://example.com"');
      expect(result).toHaveProperty('left.term', 'http://example.com');
      expect(result).toHaveProperty('left.quoted', true);
    });

    it('parses quoted URLs as field values correctly', () => {
      const result = parse('url:"http://example.com/path?query=1"');
      expect(result).toHaveProperty('left.field', 'url');
      expect(result).toHaveProperty('left.term', 'http://example.com/path?query=1');
      expect(result).toHaveProperty('left.quoted', true);
    });

    it('handles escaped colons in unquoted terms', () => {
      const result = parse('foo\\:bar');
      expect(result).toHaveProperty('left.term', 'foo\\:bar');
      expect(result).toHaveProperty('left.field', '<implicit>');
    });

    it('handles escaped colons in field values', () => {
      const result = parse('field:foo\\:bar');
      expect(result).toHaveProperty('left.field', 'field');
      expect(result).toHaveProperty('left.term', 'foo\\:bar');
    });
  });
});
