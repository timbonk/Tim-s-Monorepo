import { useState, useCallback, useMemo, useRef } from 'react';
import {
  CustomField,
  CustomFieldType,
  CustomFieldAttachmentInfo,
  SelectorCustomField,
  ObjectCustomField,
} from '../types';
import { validateCustomField } from '../utils/scopeUtils';
interface CustomFieldFormState {
  customField: CustomField;
  errorMessage: string;
  schemaValue: string;
  isSchemaPreviewExpanded: boolean;
}

interface CustomFieldFormActions {
  setCustomField: React.Dispatch<React.SetStateAction<CustomField>>;
  setErrorMessage: (error: string) => void;
  setSchemaValue: (value: string) => void;
  setIsSchemaPreviewExpanded: (expanded: boolean) => void;
  handleFieldTypeChange: (fieldType: CustomFieldType) => void;
  handleAddSelectorOption: (option: string) => boolean;
  handleRemoveSelectorOption: (option: string) => void;
  validateForm: () => string | null;
  resetForm: () => void;
  initializeForEdit: (customField: CustomField) => void;
  getFinalCustomField: () => CustomField;
  hasDefinitionChanged: () => boolean;
  originalAttachmentsRef: React.MutableRefObject<{
    attachments: CustomFieldAttachmentInfo[] | null;
    definition:
      | (Pick<CustomField, 'name' | 'description' | 'field_type' | 'examples'> & {
          schema?: any;
        })
      | null;
  }>;
}

interface UseCustomFieldFormProps {
  initialCustomField?: CustomField;
  defaultAttachments?: CustomFieldAttachmentInfo[];
}

const DEFAULT_CUSTOM_FIELD: CustomField = {
  id: '',
  field_type: CustomFieldType.STRING,
  name: '',
  description: '',
  examples: [],
  attachments: [],
};

/**
 * Custom hook for managing custom field form state and validation
 */
export const useCustomFieldForm = ({
  initialCustomField,
  defaultAttachments = [],
}: UseCustomFieldFormProps = {}): CustomFieldFormState & CustomFieldFormActions => {
  const [customField, setCustomField] = useState<CustomField>(() => ({
    ...DEFAULT_CUSTOM_FIELD,
    ...initialCustomField,
    attachments: initialCustomField?.attachments || defaultAttachments,
  }));

  const [errorMessage, setErrorMessage] = useState<string>('');
  const [schemaValue, setSchemaValue] = useState<string>(() => {
    if (initialCustomField?.field_type === CustomFieldType.OBJECT) {
      const objField = initialCustomField as ObjectCustomField;
      return objField.schema ? JSON.stringify(objField.schema, null, 2) : '';
    }
    return '';
  });
  const [isSchemaPreviewExpanded, setIsSchemaPreviewExpanded] = useState<boolean>(false);

  // Store original data for edit mode comparisons
  const originalAttachmentsRef = useRef<{
    attachments: CustomFieldAttachmentInfo[] | null;
    definition:
      | (Pick<CustomField, 'name' | 'description' | 'field_type' | 'examples'> & {
          schema?: any;
        })
      | null;
  }>({
    attachments: null,
    definition: null,
  });

  // Handle field type changes with proper cleanup
  const handleFieldTypeChange = useCallback((fieldType: CustomFieldType) => {
    setErrorMessage('');
    setCustomField((prevState) => {
      const baseField = {
        ...prevState,
        field_type: fieldType,
        examples: fieldType === CustomFieldType.STRING ? prevState.examples || [] : undefined,
      };

      // Clean up type-specific fields
      if (fieldType !== CustomFieldType.SELECTOR) {
        delete (baseField as any).options;
      }
      if (fieldType !== CustomFieldType.OBJECT) {
        delete (baseField as any).schema;
      }
      if (fieldType !== CustomFieldType.STRING) {
        delete (baseField as any).examples;
      }

      return baseField as CustomField;
    });

    // Reset schema state when changing away from object type
    if (fieldType !== CustomFieldType.OBJECT) {
      setSchemaValue('');
      setIsSchemaPreviewExpanded(false);
    }
  }, []);

  // Handle selector option management
  const handleAddSelectorOption = useCallback(
    (option: string): boolean => {
      const trimmed = option.trim();
      if (!trimmed) return false;

      const currentOptions = (customField as SelectorCustomField).options || [];
      if (currentOptions.includes(trimmed)) {
        setErrorMessage('Option already exists');
        return false;
      }

      setCustomField(
        (prev) =>
          ({
            ...prev,
            options: [...currentOptions, trimmed],
          }) as SelectorCustomField,
      );

      setErrorMessage('');
      return true;
    },
    [customField],
  );

  const handleRemoveSelectorOption = useCallback((optionToRemove: string) => {
    setCustomField(
      (prev) =>
        ({
          ...prev,
          options: ((prev as SelectorCustomField).options || []).filter(
            (opt) => opt !== optionToRemove,
          ),
        }) as SelectorCustomField,
    );
  }, []);

  // Comprehensive form validation
  const validateForm = useCallback((): string | null => {
    // Basic field validation
    const basicValidation = validateCustomField(customField);
    if (basicValidation) return basicValidation;

    // Type-specific validation
    if (customField.field_type === CustomFieldType.SELECTOR) {
      const selectorField = customField as SelectorCustomField;
      if (!selectorField.options?.length) {
        return "Options are required for the 'selector' field type.";
      }
      if (selectorField.options.some((option) => option.length < 3)) {
        return 'Selector options must be at least 3 characters in length.';
      }
    }

    if (customField.field_type === CustomFieldType.OBJECT) {
      if (!schemaValue || schemaValue.trim() === '') {
        return "JSON schema is required for the 'object' field type.";
      }
      try {
        const parsedSchema = JSON.parse(schemaValue);
        if (!parsedSchema || typeof parsedSchema !== 'object') {
          return 'JSON schema must be a valid JSON object.';
        }
      } catch (e) {
        return 'JSON schema is invalid. Please fix the syntax errors before submitting.';
      }
    }

    return null;
  }, [customField, schemaValue]);

  // Reset form to initial state
  const resetForm = useCallback(() => {
    setCustomField({
      ...DEFAULT_CUSTOM_FIELD,
      attachments: defaultAttachments,
    });
    setErrorMessage('');
    setSchemaValue('');
    setIsSchemaPreviewExpanded(false);
    originalAttachmentsRef.current = { attachments: null, definition: null };
  }, [defaultAttachments]);

  // Initialize form for editing
  const initializeForEdit = useCallback((editCustomField: CustomField) => {
    setCustomField(editCustomField);

    // Store original data for comparison
    originalAttachmentsRef.current.attachments = editCustomField.attachments
      ? [...editCustomField.attachments]
      : [];
    originalAttachmentsRef.current.definition = {
      name: editCustomField.name,
      description: editCustomField.description,
      field_type: editCustomField.field_type,
      examples: editCustomField.examples,
      schema:
        editCustomField.field_type === CustomFieldType.OBJECT ? editCustomField.schema : undefined,
    };

    // Set schema value for object types
    if (editCustomField.field_type === CustomFieldType.OBJECT) {
      const objField = editCustomField as ObjectCustomField;
      setSchemaValue(objField.schema ? JSON.stringify(objField.schema, null, 2) : '');
    } else {
      setSchemaValue('');
    }

    setIsSchemaPreviewExpanded(false);
    setErrorMessage('');
  }, []);

  // Prepare final custom field with schema parsing
  const getFinalCustomField = useCallback((): CustomField => {
    if (customField.field_type === CustomFieldType.OBJECT) {
      const parsedSchema = schemaValue ? JSON.parse(schemaValue) : undefined;
      return {
        ...customField,
        schema: parsedSchema,
      } as ObjectCustomField;
    }
    return customField;
  }, [customField, schemaValue]);

  // Check if definition metadata has changed (for edit mode optimization)
  const hasDefinitionChanged = useCallback((): boolean => {
    const original = originalAttachmentsRef.current.definition;
    if (!original) return true; // New field

    // Safely parse schema value with error handling
    let parsedSchema: any = undefined;
    if (customField.field_type === CustomFieldType.OBJECT && schemaValue) {
      try {
        parsedSchema = JSON.parse(schemaValue);
      } catch (e) {
        // Invalid JSON in schema - consider it changed to trigger validation
        return true;
      }
    }

    const current = {
      name: customField.name,
      description: customField.description,
      field_type: customField.field_type,
      examples: customField.examples,
      schema: parsedSchema,
    };

    return (
      original.name !== current.name ||
      original.description !== current.description ||
      original.field_type !== current.field_type ||
      JSON.stringify(original.examples || []) !== JSON.stringify(current.examples || []) ||
      JSON.stringify(original.schema || null) !== JSON.stringify(current.schema || null)
    );
  }, [customField, schemaValue]);

  const returnValue: CustomFieldFormState & CustomFieldFormActions = {
    // State
    customField,
    errorMessage,
    schemaValue,
    isSchemaPreviewExpanded,

    // Actions
    setCustomField,
    setErrorMessage,
    setSchemaValue,
    setIsSchemaPreviewExpanded,
    handleFieldTypeChange,
    handleAddSelectorOption,
    handleRemoveSelectorOption,
    validateForm,
    resetForm,
    initializeForEdit,

    // Computed values
    getFinalCustomField,
    hasDefinitionChanged,
    originalAttachmentsRef,
  };

  return returnValue;
};
