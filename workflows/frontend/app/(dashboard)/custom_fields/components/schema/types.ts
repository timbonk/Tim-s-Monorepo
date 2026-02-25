export type JsonSchemaNode = {
  type?: string;
  description?: string;
  properties?: Record<string, JsonSchemaNode>;
  required?: string[];
};

/**
 * Traverses a schema tree along a path and returns the target properties object.
 * @param schema - The root schema node
 * @param path - Array of property names forming the path
 * @returns The properties object at the path, or undefined if not found
 */
export const getSchemaNodeAtPath = (
  schema: JsonSchemaNode,
  path: string[],
): Record<string, JsonSchemaNode> | undefined => {
  let target: Record<string, JsonSchemaNode> | undefined = schema.properties;
  for (let i = 0; i < path.length; i++) {
    target = target?.[path[i]]?.properties;
  }
  return target;
};

/**
 * Traverses a schema tree along a path and returns the target node itself.
 * @param schema - The root schema node
 * @param path - Array of property names forming the path
 * @returns The schema node at the path, or null if not found
 */
export const getSchemaParentAtPath = (
  schema: JsonSchemaNode,
  path: string[],
): JsonSchemaNode | null => {
  let targetParent: JsonSchemaNode = schema;
  for (let i = 0; i < path.length; i++) {
    const nextNode = targetParent.properties?.[path[i]];
    if (!nextNode) return null;
    targetParent = nextNode;
  }
  return targetParent;
};

export const JSON_SCHEMA_TYPES = [
  { value: 'string', label: 'string' },
  { value: 'number', label: 'number' },
  { value: 'boolean', label: 'boolean' },
  { value: 'object', label: 'object' },
] as const;

export type JsonSchemaType = (typeof JSON_SCHEMA_TYPES)[number]['value'];

export interface SchemaBuilderProps {
  schemaValue: string;
  setSchemaValue: (val: string) => void;
  expanded: Set<string>;
  setExpanded: (v: Set<string>) => void;
}

export interface PropertyListProps {
  properties: Record<string, JsonSchemaNode>;
  requiredFields: string[]; // Changed from Set to array for proper memoization
  parentPath?: string[];
  schema: JsonSchemaNode;
  expanded: Set<string>;
  setSchemaValue: (val: string) => void;
  handleToggleExpand: (e: React.MouseEvent<HTMLButtonElement>) => void;
  handleAddChild: (e: React.MouseEvent<HTMLButtonElement>) => void;
  handleRemoveProperty: (e: React.MouseEvent<HTMLButtonElement>) => void;
  handleRenameProperty: (e: React.FocusEvent<HTMLInputElement>) => void;
  handleTypeChange: (value: string, parentPath: string, propName: string) => void;
  handleToggleRequired: (e: React.ChangeEvent<HTMLInputElement>) => void;
}

export interface PropertyRowProps {
  propName: string;
  propDef: JsonSchemaNode;
  parentPath: string[];
  fullPath: string[];
  pathKey: string;
  isExpanded: boolean;
  hasNestedProperties: boolean;
  displayType: string;
  required: Set<string>;
  schema: JsonSchemaNode;
  expanded: Set<string>;
  setSchemaValue: (val: string) => void;
  handleToggleExpand: (e: React.MouseEvent<HTMLButtonElement>) => void;
  handleAddChild: (e: React.MouseEvent<HTMLButtonElement>) => void;
  handleRemoveProperty: (e: React.MouseEvent<HTMLButtonElement>) => void;
  handleRenameProperty: (e: React.FocusEvent<HTMLInputElement>) => void;
  handleTypeChange: (value: string, parentPath: string, propName: string) => void;
  handleToggleRequired: (e: React.ChangeEvent<HTMLInputElement>) => void;
  requiredFields: string[];
}
