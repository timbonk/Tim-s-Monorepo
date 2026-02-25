import { CustomField, CustomFieldType, SelectorCustomField } from '../types';

/**
 * Factory function to create a custom field of a specific type while preserving compatible data
 */
export const createFieldOfType = (
  currentField: CustomField,
  newFieldType: CustomFieldType,
): CustomField => {
  const baseProperties = {
    id: currentField.id,
    name: currentField.name,
    description: currentField.description,
    is_archived: currentField.is_archived,
    archived: currentField.archived,
    attachments: currentField.attachments,
  };

  switch (newFieldType) {
    case CustomFieldType.STRING:
      return {
        ...baseProperties,
        field_type: CustomFieldType.STRING,
        examples: currentField.field_type === CustomFieldType.STRING ? currentField.examples : [],
      };

    case CustomFieldType.NUMBER:
    case CustomFieldType.BOOLEAN:
      return {
        ...baseProperties,
        field_type: newFieldType,
      };

    case CustomFieldType.SELECTOR:
      return {
        ...baseProperties,
        field_type: CustomFieldType.SELECTOR,
        options: currentField.field_type === CustomFieldType.SELECTOR ? currentField.options : [],
      };

    case CustomFieldType.OBJECT:
      return {
        ...baseProperties,
        field_type: CustomFieldType.OBJECT,
        schema:
          currentField.field_type === CustomFieldType.OBJECT ? currentField.schema : undefined,
      };

    default: {
      // This should never happen due to TypeScript exhaustiveness checking
      const _exhaustiveCheck: never = newFieldType;
      throw new Error(`Unknown field type: ${newFieldType}`);
    }
  }
};

/**
 * Updates a custom field's name property
 */
export const updateFieldName = (field: CustomField, name: string): CustomField => ({
  ...field,
  name,
});

/**
 * Updates a custom field's description property
 */
export const updateFieldDescription = (field: CustomField, description: string): CustomField => ({
  ...field,
  description,
});

/**
 * Updates examples for a STRING type custom field
 */
export const updateFieldExamples = (field: CustomField, examples: string[]): CustomField => {
  if (field.field_type !== CustomFieldType.STRING) {
    return field;
  }
  return {
    ...field,
    examples,
  };
};

/**
 * Adds an option to a SELECTOR type custom field
 */
export const addSelectorOption = (field: CustomField, option: string): CustomField => {
  if (field.field_type !== CustomFieldType.SELECTOR) {
    return field;
  }

  const selectorField = field as SelectorCustomField;
  const currentOptions = selectorField.options || [];

  if (currentOptions.includes(option)) {
    return field; // Option already exists
  }

  return {
    ...selectorField,
    options: [...currentOptions, option],
  };
};

/**
 * Removes an option from a SELECTOR type custom field
 */
export const removeSelectorOption = (field: CustomField, optionToRemove: string): CustomField => {
  if (field.field_type !== CustomFieldType.SELECTOR) {
    return field;
  }

  const selectorField = field as SelectorCustomField;
  const currentOptions = selectorField.options || [];

  return {
    ...selectorField,
    options: currentOptions.filter((option) => option !== optionToRemove),
  };
};

/**
 * Updates schema for an OBJECT type custom field
 */
export const updateObjectSchema = (
  field: CustomField,
  schema: Record<string, any> | undefined,
): CustomField => {
  if (field.field_type !== CustomFieldType.OBJECT) {
    return field;
  }

  return {
    ...field,
    schema,
  };
};
