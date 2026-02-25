/**
 * Markdown Compatibility Validator for BlockNote
 *
 * Validates that a BlockNote document only contains features that survive
 * markdown round-tripping. Run this before saving to catch incompatible content.
 */

export interface ValidationError {
  path: string;
  message: string;
}

export interface ValidationResult {
  valid: boolean;
  errors: ValidationError[];
}

interface InlineContent {
  type: string;
  text?: string;
  props?: Record<string, unknown>;
  styles?: Record<string, unknown>;
}

interface Block {
  type: string;
  props?: Record<string, unknown>;
  content?: InlineContent[] | string;
  children?: Block[];
}

const FORBIDDEN_BLOCK_TYPES = ['image', 'video', 'audio', 'file'];
const LOSSY_BLOCK_TYPES = ['toggleListItem'];
const IDENTIFIER_REGEX = /^[a-zA-Z_][a-zA-Z0-9_]*$/;

// Only these block types can have children that survive markdown round-trip
const BLOCKS_WITH_CHILDREN = ['bulletListItem', 'numberedListItem', 'checkListItem'];

/**
 * Validates a BlockNote document for markdown compatibility.
 *
 * @param blocks - Array of BlockNote blocks
 * @returns ValidationResult with valid flag and array of errors
 */
export const validateForMarkdown = (blocks: Block[]): ValidationResult => {
  const errors: ValidationError[] = [];

  function validateBlock(block: Block, path: string) {
    // 1. Forbidden block types (not in schema)
    if (FORBIDDEN_BLOCK_TYPES.includes(block.type)) {
      errors.push({
        path,
        message: `Block type "${block.type}" is not supported`,
      });
      return;
    }

    // 2. Lossy block types
    if (LOSSY_BLOCK_TYPES.includes(block.type)) {
      errors.push({
        path,
        message: `Block type "${block.type}" does not survive markdown conversion`,
      });
    }

    // 3. Lossy block props
    if (block.props?.textColor && block.props.textColor !== 'default') {
      errors.push({
        path,
        message: 'Text color does not survive markdown conversion',
      });
    }
    if (block.props?.backgroundColor && block.props.backgroundColor !== 'default') {
      errors.push({
        path,
        message: 'Background color does not survive markdown conversion',
      });
    }
    if (block.props?.textAlignment && block.props.textAlignment !== 'left') {
      errors.push({
        path,
        message: 'Text alignment does not survive markdown conversion',
      });
    }
    if (block.props?.isToggleable) {
      errors.push({
        path,
        message: 'Toggle behavior does not survive markdown conversion',
      });
    }

    // 4. Children on non-list blocks (would be un-nested)
    if (block.children && block.children.length > 0 && !BLOCKS_WITH_CHILDREN.includes(block.type)) {
      errors.push({
        path,
        message: `Children of "${block.type}" blocks are un-nested during markdown conversion`,
      });
    }

    // 5. Inline content validation (still validate children even if they'll be un-nested)
    if (Array.isArray(block.content)) {
      block.content.forEach((item, i) => {
        const itemPath = `${path}.content[${i}]`;

        // Lossy inline styles
        if (item.styles?.underline) {
          errors.push({
            path: itemPath,
            message: 'Underline does not survive markdown conversion',
          });
        }
        if (item.styles?.textColor) {
          errors.push({
            path: itemPath,
            message: 'Text color does not survive markdown conversion',
          });
        }
        if (item.styles?.backgroundColor) {
          errors.push({
            path: itemPath,
            message: 'Background color does not survive markdown conversion',
          });
        }

        // Custom type validation
        if (item.type === 'mention') {
          const mention = item.props?.mention;
          if (typeof mention !== 'string' || !IDENTIFIER_REGEX.test(mention)) {
            errors.push({
              path: itemPath,
              message: `Invalid mention name "${mention}" - must be a valid identifier`,
            });
          }
        }
        if (item.type === 'action') {
          const actionName = item.props?.actionName;
          if (typeof actionName !== 'string' || !IDENTIFIER_REGEX.test(actionName)) {
            errors.push({
              path: itemPath,
              message: `Invalid action name "${actionName}" - must be a valid identifier`,
            });
          }
        }
      });
    }

    // 6. Recurse into children
    if (Array.isArray(block.children)) {
      block.children.forEach((child, i) => {
        validateBlock(child, `${path}.children[${i}]`);
      });
    }
  }

  blocks.forEach((block, i) => validateBlock(block, `blocks[${i}]`));

  return {
    valid: errors.length === 0,
    errors,
  };
};
