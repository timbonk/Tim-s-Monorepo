import type {
  LuceneASTIface,
  LuceneNodeIface,
  LuceneRangeExpIface,
  LuceneTermFieldExpIface,
} from 'src/clients/lucene/index.js';
import type { TransformContextIface, GeneratorIface, FieldMappingIface } from './types.js';
import {
  resolveField,
  getImplicitFieldMapping,
  isCustomField,
  resolveCustomField,
} from './schema.js';
import { decodeSpecialTokens } from './encode.js';

const IMPLICIT_FIELD = '<implicit>';

// Type for nodes with nodeType discriminator
type NodeWithType = { nodeType: 'term' | 'range'; field: string };

// Type guards for Lucene AST
const isEmptyAST = (node: LuceneASTIface | LuceneNodeIface): node is Record<string, never> => {
  return Object.keys(node).length === 0;
};

const hasLeft = (
  node: LuceneASTIface | LuceneNodeIface,
): node is LuceneNodeIface & { left: unknown } => {
  return 'left' in node && node.left != null;
};

const hasRight = (
  node: LuceneASTIface | LuceneNodeIface,
): node is LuceneNodeIface & { right: unknown } => {
  return 'right' in node && node.right != null;
};

const hasOperator = (
  node: LuceneASTIface | LuceneNodeIface,
): node is LuceneNodeIface & { operator: string } => {
  return 'operator' in node && node.operator != null;
};

const hasNodeType = (node: unknown): node is NodeWithType => {
  return node != null && typeof node === 'object' && 'nodeType' in node;
};

const isParenthesized = (node: unknown): boolean => {
  return (
    node != null &&
    typeof node === 'object' &&
    'parenthesized' in node &&
    (node as { parenthesized?: boolean }).parenthesized === true
  );
};

const getField = (node: unknown): string | null => {
  if (node != null && typeof node === 'object' && 'field' in node) {
    return (node as { field: string }).field;
  }
  return null;
};

// Map Lucene operators to SQL
const mapOperator = (op: string): string => {
  switch (op) {
    case 'NOT':
    case 'AND NOT':
      return 'AND NOT';
    case 'OR NOT':
      return 'OR NOT';
    case '&&':
    case '<implicit>':
    case 'AND':
      return 'AND';
    case '||':
    case 'OR':
      return 'OR';
    default:
      throw new Error(`Unexpected operator: ${op}`);
  }
};

// Resolve a field name to its mapping, throwing if not found
const resolveFieldOrThrow = (fieldName: string, ctx: TransformContextIface): FieldMappingIface => {
  if (fieldName === IMPLICIT_FIELD) {
    const mapping = getImplicitFieldMapping();
    ctx.tables.add(mapping.table);
    return mapping;
  }

  const mapping = resolveField(fieldName);
  if (mapping == null) {
    throw new Error(`Unknown field: '${fieldName}'`);
  }
  ctx.tables.add(mapping.table);
  return mapping;
};

// Normalize for comparison: lowercase and strip underscores so
// snake_case ("user_ended") matches PascalCase enum keys ("UserEnded")
const normalizeForEnumMatch = (s: string): string => s.toLowerCase().replace(/_/g, '');

// Convert enum name to numeric value if applicable
const resolveEnumValue = (value: string, mapping: FieldMappingIface): string => {
  if (mapping.enum == null) {
    return value;
  }

  const normalized = normalizeForEnumMatch(value);
  for (const [name, numValue] of Object.entries(mapping.enum)) {
    if (normalizeForEnumMatch(name) === normalized) {
      return String(numValue);
    }
  }

  // Not an enum name, return as-is (might be a numeric value already)
  return value;
};

// Get or create a JOIN alias for a custom field
// Reuses the same alias for the same field name to avoid Cartesian product with OR queries
const getOrCreateCustomFieldAlias = (ctx: TransformContextIface, fieldName: string): string => {
  const existing = ctx.customFieldAliases.get(fieldName);
  if (existing != null) {
    return existing;
  }
  const alias = `cf${ctx.customFieldJoinCount}`;
  ctx.customFieldJoinCount += 1;
  ctx.customFieldAliases.set(fieldName, alias);
  return alias;
};

// Transform a custom field term expression
const transformCustomFieldTermExp = (
  node: LuceneTermFieldExpIface,
  customFieldName: string,
  isNegated: boolean,
  gen: GeneratorIface,
  ctx: TransformContextIface,
): string => {
  ctx.tables.add('custom_fields');
  const alias = getOrCreateCustomFieldAlias(ctx, customFieldName);

  // Decode special tokens (URL workaround)
  let term = decodeSpecialTokens(node.term);

  // Existence check: cf.fieldName:*
  if (!node.quoted && term === '*') {
    return gen.customFieldExists(alias, customFieldName, isNegated, ctx.params);
  }

  // Exact match for quoted terms
  if (node.quoted) {
    return gen.customFieldEq(alias, customFieldName, term, isNegated, ctx.params);
  }

  // Comparison operators embedded in term
  if (term.startsWith('>=')) {
    const value = term.slice(2);
    return isNegated
      ? gen.customFieldCompare(alias, customFieldName, '<', value, ctx.params)
      : gen.customFieldCompare(alias, customFieldName, '>=', value, ctx.params);
  }
  if (term.startsWith('<=')) {
    const value = term.slice(2);
    return isNegated
      ? gen.customFieldCompare(alias, customFieldName, '>', value, ctx.params)
      : gen.customFieldCompare(alias, customFieldName, '<=', value, ctx.params);
  }
  if (term.startsWith('>')) {
    const value = term.slice(1);
    return isNegated
      ? gen.customFieldCompare(alias, customFieldName, '<=', value, ctx.params)
      : gen.customFieldCompare(alias, customFieldName, '>', value, ctx.params);
  }
  if (term.startsWith('<')) {
    const value = term.slice(1);
    return isNegated
      ? gen.customFieldCompare(alias, customFieldName, '>=', value, ctx.params)
      : gen.customFieldCompare(alias, customFieldName, '<', value, ctx.params);
  }

  // Wildcard handling
  let prefixWildcard = false;
  let suffixWildcard = false;
  if (term.startsWith('*')) {
    prefixWildcard = true;
    term = term.slice(1);
  }
  if (term.endsWith('*')) {
    suffixWildcard = true;
    term = term.slice(0, -1);
  }

  // Regex is not supported
  if (node.regex) {
    throw new Error('Regex search is not supported');
  }

  return gen.customFieldSearch(
    alias,
    customFieldName,
    term,
    isNegated,
    prefixWildcard,
    suffixWildcard,
    ctx.params,
  );
};

// Transform a custom field range expression
const transformCustomFieldRangeExp = (
  node: LuceneRangeExpIface,
  customFieldName: string,
  isNegated: boolean,
  gen: GeneratorIface,
  ctx: TransformContextIface,
): string => {
  ctx.tables.add('custom_fields');
  const alias = getOrCreateCustomFieldAlias(ctx, customFieldName);

  return gen.customFieldRange(
    alias,
    customFieldName,
    decodeSpecialTokens(node.termMin),
    decodeSpecialTokens(node.termMax),
    node.inclusive,
    isNegated,
    ctx.params,
  );
};

// Transform a term field expression (term search)
const transformTermFieldExp = (
  node: LuceneTermFieldExpIface,
  gen: GeneratorIface,
  ctx: TransformContextIface,
): string => {
  const rawField = node.field;
  const isNegatedField = rawField.startsWith('-');
  const fieldName = isNegatedField ? rawField.slice(1) : rawField;

  // Check for negated prefix on the term itself (e.g., `-foo` as bare term, or inside
  // a field group like `agent_name:(-support)`). Per standard Lucene behavior, `-` is
  // always a boolean negation operator. Users who need literal negative values should
  // quote them (e.g., `level:"-5"`).
  // XOR: double negation (-field:-value) cancels out, single negation applies
  const hasNegatedPrefix = node.prefix === '-' || node.prefix === '!';
  const isNegated = isNegatedField !== hasNegatedPrefix;

  // Check for custom field (cf.* prefix)
  const customField = resolveCustomField(fieldName);
  if (customField != null) {
    return transformCustomFieldTermExp(node, customField.fieldName, isNegated, gen, ctx);
  }

  const mapping = resolveFieldOrThrow(fieldName, ctx);
  const column = mapping.column;
  const type = mapping.type;

  // Decode special tokens (URL workaround)
  let term = decodeSpecialTokens(node.term);

  // Convert enum names to numeric values (e.g., status:Active -> status:1)
  term = resolveEnumValue(term, mapping);

  // Exact match for quoted terms (except implicit field which still uses substring)
  if (node.quoted && fieldName !== IMPLICIT_FIELD) {
    return gen.eq(column, term, isNegated, type, ctx.params);
  }

  // Existence check: field:*
  if (!node.quoted && term === '*') {
    return gen.isNotNull(column, isNegated, type);
  }

  // Comparison operators embedded in term
  // Note: Extract operator first, then resolve enum value on the extracted value
  // (resolveEnumValue is already called on full term, but ">=Active" won't match any enum)
  if (!node.quoted) {
    if (term.startsWith('>=')) {
      const value = resolveEnumValue(term.slice(2), mapping);
      return isNegated
        ? gen.compare(column, '<', value, type, ctx.params)
        : gen.compare(column, '>=', value, type, ctx.params);
    }
    if (term.startsWith('<=')) {
      const value = resolveEnumValue(term.slice(2), mapping);
      return isNegated
        ? gen.compare(column, '>', value, type, ctx.params)
        : gen.compare(column, '<=', value, type, ctx.params);
    }
    if (term.startsWith('>')) {
      const value = resolveEnumValue(term.slice(1), mapping);
      return isNegated
        ? gen.compare(column, '<=', value, type, ctx.params)
        : gen.compare(column, '>', value, type, ctx.params);
    }
    if (term.startsWith('<')) {
      const value = resolveEnumValue(term.slice(1), mapping);
      return isNegated
        ? gen.compare(column, '>=', value, type, ctx.params)
        : gen.compare(column, '<', value, type, ctx.params);
    }
  }

  // Wildcard handling
  let prefixWildcard = false;
  let suffixWildcard = false;
  if (!node.quoted) {
    if (term.startsWith('*')) {
      prefixWildcard = true;
      term = term.slice(1);
    }
    if (term.endsWith('*')) {
      suffixWildcard = true;
      term = term.slice(0, -1);
    }
  }

  // Regex is not supported
  if (node.regex) {
    throw new Error('Regex search is not supported');
  }

  return gen.fieldSearch(column, term, isNegated, prefixWildcard, suffixWildcard, type, ctx.params);
};

// Check if a value matches an enum name (uses normalizeForEnumMatch for consistency with resolveEnumValue)
const isEnumName = (value: string, mapping: FieldMappingIface): boolean => {
  if (mapping.enum == null) {
    return false;
  }
  const normalized = normalizeForEnumMatch(value);
  return Object.keys(mapping.enum).some((name) => normalizeForEnumMatch(name) === normalized);
};

// Transform a range expression
const transformRangeExp = (
  node: LuceneRangeExpIface & { field: string },
  gen: GeneratorIface,
  ctx: TransformContextIface,
): string => {
  const rawField = node.field;
  const isNegatedField = rawField.startsWith('-');
  const fieldName = isNegatedField ? rawField.slice(1) : rawField;

  // Check for custom field (cf.* prefix)
  const customField = resolveCustomField(fieldName);
  if (customField != null) {
    return transformCustomFieldRangeExp(node, customField.fieldName, isNegatedField, gen, ctx);
  }

  const mapping = resolveFieldOrThrow(fieldName, ctx);
  const column = mapping.column;
  const type = mapping.type;

  const termMin = decodeSpecialTokens(node.termMin);
  const termMax = decodeSpecialTokens(node.termMax);

  // Reject enum names in range expressions - numeric ordering is arbitrary/internal
  if (mapping.enum != null) {
    if (termMin !== '*' && isEnumName(termMin, mapping)) {
      throw new Error(
        'Enum names not supported in range expressions. Use numeric values or OR syntax (e.g., status:Active OR status:Failed)',
      );
    }
    if (termMax !== '*' && isEnumName(termMax, mapping)) {
      throw new Error(
        'Enum names not supported in range expressions. Use numeric values or OR syntax (e.g., status:Active OR status:Failed)',
      );
    }
  }

  return gen.range(column, termMin, termMax, node.inclusive, isNegatedField, type, ctx.params);
};

// Main recursive transform function
export const transformNode = (
  node: LuceneASTIface | LuceneNodeIface,
  gen: GeneratorIface,
  ctx: TransformContextIface,
): string => {
  // Empty AST
  if (isEmptyAST(node)) {
    return '';
  }

  // Range or term expression (discriminated by nodeType)
  if (hasNodeType(node)) {
    if (node.nodeType === 'range') {
      return transformRangeExp(node as LuceneRangeExpIface & { field: string }, gen, ctx);
    }
    // nodeType === 'term'
    return transformTermFieldExp(node as LuceneTermFieldExpIface, gen, ctx);
  }

  // Binary or unary node
  if (hasLeft(node)) {
    const parenthesized = isParenthesized(node);
    const field = getField(node);

    // Check for negated parenthesized field group: -field:(terms)
    const isNegatedAndParenthesized = parenthesized && field != null && field.startsWith('-');

    // Update context for field groups like `foo:(bar baz)`
    // The AST puts the field on the parenthesized node, not the inner terms
    // Skip context update for custom fields - they're handled separately in transformCustomField*
    // Note: We mutate ctx in place and restore after to preserve customFieldJoinCount updates
    const savedImplicitColumn = ctx.implicitColumn;
    const savedIsNegatedAndParenthesized = ctx.isNegatedAndParenthesized;
    if (field != null && parenthesized && field !== IMPLICIT_FIELD) {
      const fieldWithoutNegation = field.startsWith('-') ? field.slice(1) : field;
      if (!isCustomField(fieldWithoutNegation)) {
        const mapping = resolveFieldOrThrow(fieldWithoutNegation, ctx);
        ctx.implicitColumn = mapping.column;
        ctx.isNegatedAndParenthesized = isNegatedAndParenthesized;
      }
    }

    // Propagate field to inner nodes that have implicit field
    const propagateField = (innerNode: unknown): unknown => {
      if (innerNode == null || typeof innerNode !== 'object') return innerNode;

      const obj = innerNode as Record<string, unknown>;

      // Stop propagation at nested field groups - they have their own field scope
      // A nested field group is parenthesized with a non-implicit field
      if (obj.parenthesized === true && 'field' in obj && obj.field !== IMPLICIT_FIELD) {
        return innerNode; // Don't modify nested field groups
      }

      // If this is a term or range expression with implicit field, override it
      // Term nodes have 'term', range nodes have 'termMin'/'termMax'
      if (
        ('term' in obj || 'termMin' in obj) &&
        'field' in obj &&
        obj.field === IMPLICIT_FIELD &&
        field != null &&
        field !== IMPLICIT_FIELD
      ) {
        const fieldWithoutNegation = field.startsWith('-') ? field.slice(1) : field;
        return { ...obj, field: fieldWithoutNegation };
      }

      // Recursively process left and right
      const result: Record<string, unknown> = { ...obj };
      if ('left' in obj) {
        result.left = propagateField(obj.left);
      }
      if ('right' in obj) {
        result.right = propagateField(obj.right);
      }
      return result;
    };

    const processedLeft =
      field != null && parenthesized && field !== IMPLICIT_FIELD
        ? propagateField(node.left)
        : node.left;

    const leftSql = transformNode(processedLeft as LuceneNodeIface, gen, ctx);

    let finalResult: string;

    if (hasRight(node) && hasOperator(node)) {
      const operator = mapOperator(node.operator);
      const processedRight =
        field != null && parenthesized && field !== IMPLICIT_FIELD
          ? propagateField(node.right)
          : node.right;
      const rightSql = transformNode(processedRight as LuceneNodeIface, gen, ctx);

      const combined = `${leftSql} ${operator} ${rightSql}`;

      if (isNegatedAndParenthesized) {
        finalResult = `(NOT (${combined}))`;
      } else if (parenthesized) {
        finalResult = `(${combined})`;
      } else {
        finalResult = combined;
      }
    } else {
      // Left-only node (possibly with 'start' operator like `NOT foo`)
      const startOp = 'start' in node ? (node as { start?: string }).start : undefined;

      let result = leftSql;
      if (startOp === 'NOT') {
        result = `NOT ${leftSql}`;
      }

      if (isNegatedAndParenthesized) {
        finalResult = `(NOT (${result}))`;
      } else if (parenthesized) {
        finalResult = `(${result})`;
      } else {
        finalResult = result;
      }
    }

    // Restore context
    ctx.implicitColumn = savedImplicitColumn;
    ctx.isNegatedAndParenthesized = savedIsNegatedAndParenthesized;

    return finalResult;
  }

  // Operator-only node (shouldn't happen in well-formed queries)
  if (hasOperator(node) && !hasLeft(node)) {
    throw new Error(`Unexpected operator-only node: ${node.operator}`);
  }

  throw new Error(`Unknown node type: ${JSON.stringify(node)}`);
};
