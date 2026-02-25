'use client';

import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';
import { Switch } from '@/components/ui/switch';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { useAtomValue } from 'jotai';
import React, { useState, useCallback, useRef, useLayoutEffect, useMemo } from 'react';
import { toast } from 'sonner';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import {
  CustomField,
  CustomFieldType,
  StandardCustomField,
  SelectorCustomField,
  ObjectCustomField,
  CustomFieldAttachmentScopePayload,
  CustomFieldAttachmentInfo,
  CustomFieldScope,
  isCustomFieldArchived,
} from '../../types';
import {
  CUSTOM_FIELD_STATUS,
  FormStep,
  STEP_LABELS,
  TOTAL_STEPS,
  TOTAL_STEPS_WITH_MODEL,
  DEFAULT_OBJECT_SCHEMA_TEMPLATE,
  SchemaEditorMode,
  ReasoningEffort,
  ModelConfigMode,
  CUSTOM_FIELD_MODELS,
  MODEL_CONFIG_MODE_OPTIONS,
  REASONING_EFFORT_OPTIONS,
} from '../../types/constants';
import { LLMOptions } from '../../../agents/types';
import {
  createFieldOfType,
  updateFieldName,
  updateFieldDescription,
  updateFieldExamples,
  addSelectorOption,
  removeSelectorOption,
} from '../../utils/formUtils';
import { createInputChangeHandler, createCodeEditorChangeHandler } from '../../utils/inputHandlers';
import { Badge } from '@/components/ui/badge';
import { UseMutateFunction } from '@tanstack/react-query';
import { Body, BodySmall } from '@/components/typography/brand';
import { isSnakeCase } from '@/lib/strings/isSnakeCase';
import { customFieldTypesList } from '@/lists/customFields/customFieldTypesList';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { useIsLeastRole } from '@/hooks/auth/useIsLeastRole';
import type { AuthRole as AuthRoleType } from '@/types/auth';
import CodeEditor from '@/components/inputs/CodeEditor';
import { JsonSchemaViewer } from '../../../actions/[action_id]/components/json-schema-validator';
import { ChevronDown, ChevronRight, Plus, X, Check, Code, Blocks } from 'lucide-react';
import { useAllTeams } from '../../../teams/page.state';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import { AttachmentManager } from '../AttachmentManager';
import {
  useAddCustomFieldAttachment,
  useUpdateCustomFieldAttachment,
  useDeleteCustomFieldAttachment,
  useGetAllCustomFields,
} from '../../page.state';
import { cn } from '@/lib/utils';
import { SchemaBuilder } from '../schema/SchemaBuilder';
import { StepIndicator } from './StepIndicator';
import DescriptionInput from '../inputs/DescriptionInput';

interface CustomFieldDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
  initialCustomField?: CustomField;
  onSubmit: UseMutateFunction<
    {
      success: boolean;
      id?: string;
      partialSuccess?: boolean;
      failedAttachments?: Array<{ index: number; error: string }>;
    },
    Error,
    CustomField
  >;
  showModelConfig?: boolean; // Only show model config for AQA rubrics view
}

const CustomFieldDialog = ({
  isOpen,
  onClose,
  onSuccess,
  initialCustomField,
  onSubmit,
  showModelConfig = false,
}: CustomFieldDialogProps) => {
  const isMember = useIsMemberRole();
  const isOrgAdmin = useIsLeastRole('Admin' as AuthRoleType);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  // Use ref to capture latest activeTeamId without triggering re-initialization
  const activeTeamIdRef = useRef(activeTeamId);
  useLayoutEffect(() => {
    activeTeamIdRef.current = activeTeamId;
  }, [activeTeamId]);

  // Teams list (used for friendly names in default scope)
  const { data: teamsData } = useAllTeams();

  // Create default custom field based on user role
  // Uses ref to access latest team without re-creating function
  const getDefaultCustomField = useCallback((): CustomField => {
    const baseField: CustomField = {
      id: '',
      field_type: CustomFieldType.STRING,
      name: '',
      description: '',
      examples: [],
      attachments: [],
    };

    // Pre-populate attachments with TEAM scope by default
    const currentTeamId = activeTeamIdRef.current;
    if (currentTeamId) {
      const teamName =
        (teamsData as any[] | undefined)?.find((t: any) => t?.id === currentTeamId)?.name ?? null;
      baseField.attachments = [
        {
          enabled: true,
          scope: CustomFieldScope.TEAM,
          org_id: '',
          team_id: currentTeamId,
          team_name: teamName,
        },
      ];
    }

    return baseField;
  }, [teamsData]);

  const [customField, setCustomField] = useState<CustomField>(
    initialCustomField || getDefaultCustomField(),
  );
  const [errorMessage, setErrorMessage] = useState<string>('');
  const [schemaValue, setSchemaValue] = useState<string>(() => {
    if (
      initialCustomField?.field_type === CustomFieldType.OBJECT &&
      (initialCustomField as ObjectCustomField).schema
    ) {
      return JSON.stringify((initialCustomField as ObjectCustomField).schema, null, 2);
    }
    return '';
  });
  const [schemaEditorMode, setSchemaEditorMode] = useState<SchemaEditorMode>(
    SchemaEditorMode.BUILDER,
  );
  const handleClickBuilderMode = useCallback(
    () => setSchemaEditorMode(SchemaEditorMode.BUILDER),
    [],
  );
  const handleClickJsonMode = useCallback(() => setSchemaEditorMode(SchemaEditorMode.JSON), []);
  const [expandedSchemaProps, setExpandedSchemaProps] = useState<Set<string>>(new Set());

  // Multi-step form state
  const [currentStep, setCurrentStep] = useState<FormStep>(FormStep.BASIC_INFO);
  const [completedSteps, setCompletedSteps] = useState<Set<FormStep>>(new Set());

  // Data for scope selectors
  const { data: existingFields } = useGetAllCustomFields(CUSTOM_FIELD_STATUS.ACTIVE);

  // Attachment management hooks
  const addAttachmentMutation = useAddCustomFieldAttachment();
  const updateAttachmentMutation = useUpdateCustomFieldAttachment();
  const deleteAttachmentMutation = useDeleteCustomFieldAttachment();
  const [newSelectorOption, setNewSelectorOption] = useState<string>('');
  const [newExampleValue, setNewExampleValue] = useState<string>('');

  const isEditMode = !!initialCustomField;

  // Calculate total steps dynamically based on whether model config is shown
  const totalSteps = showModelConfig ? TOTAL_STEPS_WITH_MODEL : TOTAL_STEPS;

  const resetForm = useCallback(() => {
    setCustomField(getDefaultCustomField());
    setErrorMessage('');
    setSchemaValue('');
    setCurrentStep(FormStep.BASIC_INFO);
    setCompletedSteps(new Set());
  }, [getDefaultCustomField]);

  // Check for duplicate field name - reused in validation and UI
  const isDuplicateName = useMemo(() => {
    if (!customField.name || !existingFields) return false;
    return existingFields.some(
      (field: CustomField) => field.name === customField.name && field.id !== customField.id,
    );
  }, [customField.name, customField.id, existingFields]);

  // Step validation functions
  const validateBasicInfo = useCallback((): { valid: boolean; error?: string } => {
    if (!customField.name) {
      return { valid: false, error: 'Field name is required' };
    }
    if (!isSnakeCase(customField.name)) {
      return {
        valid: false,
        error: 'Field name must be in snake case (e.g. customer_order_id)',
      };
    }
    if (customField.name.length < 3) {
      return { valid: false, error: 'Field name must be at least 3 characters long' };
    }
    if (isDuplicateName) {
      return {
        valid: false,
        error: `A custom field with the name "${customField.name}" already exists`,
      };
    }
    if (!customField.description) {
      return { valid: false, error: 'Description is required' };
    }
    if (customField.description.length < 10) {
      return { valid: false, error: 'Description must be at least 10 characters long' };
    }
    if (!customField.field_type) {
      return { valid: false, error: 'Field type is required' };
    }
    return { valid: true };
  }, [customField, isDuplicateName]);

  const validateScope = useCallback((): { valid: boolean; error?: string } => {
    if (!customField.attachments || customField.attachments.length === 0) {
      return { valid: false, error: 'At least one scope is required' };
    }
    // In CREATE mode, require at least one enabled attachment
    // In EDIT mode, allow saving with all attachments disabled
    if (!isEditMode && !customField.attachments.some((att) => att.enabled)) {
      return { valid: false, error: 'At least one scope must be enabled' };
    }
    return { valid: true };
  }, [customField.attachments, isEditMode]);

  const validateConfiguration = useCallback((): { valid: boolean; error?: string } => {
    if (customField.field_type === CustomFieldType.SELECTOR) {
      const selectorField = customField as SelectorCustomField;
      if (
        !selectorField.options ||
        !Array.isArray(selectorField.options) ||
        selectorField.options.length === 0
      ) {
        return {
          valid: false,
          error: "Options are required for the 'selector' field type",
        };
      }
      if (selectorField.options.some((option) => option.length < 3)) {
        return {
          valid: false,
          error: 'Selector options must be at least 3 characters in length',
        };
      }
    }

    if (customField.field_type === CustomFieldType.OBJECT) {
      if (!schemaValue || schemaValue.trim() === '') {
        return {
          valid: false,
          error: "JSON schema is required for the 'object' field type",
        };
      }
      try {
        const parsedSchema = JSON.parse(schemaValue);
        if (!parsedSchema || typeof parsedSchema !== 'object') {
          return { valid: false, error: 'JSON schema must be a valid JSON object' };
        }
      } catch (e) {
        return {
          valid: false,
          error: 'JSON schema is invalid. Please fix the syntax errors before submitting',
        };
      }
    }
    return { valid: true };
  }, [customField, schemaValue]);

  // Keep a snapshot of attachments when dialog opens in edit mode
  const originalAttachmentsRef = useRef<CustomFieldAttachmentInfo[] | null>(null);
  // Store original definition data - includes all possible type-specific fields
  const originalDefinitionRef = useRef<{
    name: string;
    description: string;
    field_type: CustomFieldType;
    examples?: string[];
    options?: string[];
    schema?: Record<string, any>;
    llm_model_config?: {
      model?: string | null;
      reasoning_effort?: ReasoningEffort | null;
    };
    premium_system_prompt?: string;
    premium_user_message?: string;
    is_message_level?: boolean;
    is_computed?: boolean;
  } | null>(null);

  // Navigation handlers
  const handleNext = useCallback(() => {
    setErrorMessage('');

    // Validate current step
    let validation: { valid: boolean; error?: string };
    switch (currentStep) {
      case FormStep.BASIC_INFO:
        validation = validateBasicInfo();
        break;
      case FormStep.SCOPE:
        validation = validateScope();
        break;
      case FormStep.CONFIGURATION:
        validation = validateConfiguration();
        break;
      case FormStep.ADVANCED:
        validation = { valid: true }; // Model config is optional
        break;
      default:
        validation = { valid: true };
    }

    if (!validation.valid) {
      setErrorMessage(validation.error || 'Please fix the errors before continuing');
      return;
    }

    // Mark current step as completed
    setCompletedSteps((prev) => new Set(prev).add(currentStep));

    // Move to next step
    const lastStep = showModelConfig ? FormStep.ADVANCED : FormStep.CONFIGURATION;
    if (currentStep < lastStep) {
      setCurrentStep((currentStep + 1) as FormStep);
    }
  }, [currentStep, showModelConfig, validateBasicInfo, validateScope, validateConfiguration]);

  const handleBack = useCallback(() => {
    setErrorMessage('');
    if (currentStep > FormStep.BASIC_INFO) {
      setCurrentStep((currentStep - 1) as FormStep);
    }
  }, [currentStep]);

  const handleStepClick = useCallback((step: FormStep) => {
    setErrorMessage('');
    setCurrentStep(step);
  }, []);

  // Initialize state for create/edit - ONLY run when dialog opens/closes
  React.useEffect(() => {
    if (!isOpen) {
      // Reset when dialog closes
      return;
    }

    if (isEditMode && initialCustomField) {
      setCustomField({ ...initialCustomField });
      originalAttachmentsRef.current = (initialCustomField.attachments || []).map((a) => ({
        ...a,
      }));

      // Store original definition based on field type
      const baseDefinition = {
        name: initialCustomField.name,
        description: initialCustomField.description,
        field_type: initialCustomField.field_type,
        llm_model_config: initialCustomField.llm_model_config,
        premium_system_prompt: initialCustomField.premium_system_prompt,
        premium_user_message: initialCustomField.premium_user_message,
        is_message_level: initialCustomField.is_message_level,
        is_computed: initialCustomField.is_computed,
      };

      // Add type-specific properties
      if (initialCustomField.field_type === CustomFieldType.STRING) {
        originalDefinitionRef.current = {
          ...baseDefinition,
          examples: (initialCustomField as StandardCustomField).examples,
        };
      } else if (initialCustomField.field_type === CustomFieldType.SELECTOR) {
        originalDefinitionRef.current = {
          ...baseDefinition,
          options: (initialCustomField as SelectorCustomField).options,
        };
      } else if (initialCustomField.field_type === CustomFieldType.OBJECT) {
        const objField = initialCustomField as ObjectCustomField;
        originalDefinitionRef.current = {
          ...baseDefinition,
          schema: objField.schema,
        };
        // Set schema value for the editor
        if (objField.schema) {
          setSchemaValue(JSON.stringify(objField.schema, null, 2));
        } else {
          setSchemaValue('');
        }
      } else {
        originalDefinitionRef.current = baseDefinition;
        setSchemaValue('');
      }

      // In edit mode, mark all steps as accessible
      const stepsToComplete = new Set([
        FormStep.BASIC_INFO,
        FormStep.SCOPE,
        FormStep.CONFIGURATION,
        ...(showModelConfig ? [FormStep.ADVANCED] : []),
      ]);
      setCompletedSteps(stepsToComplete);
      setCurrentStep(FormStep.BASIC_INFO);
    } else if (!isEditMode) {
      setCustomField(getDefaultCustomField());
      originalAttachmentsRef.current = null;
      setErrorMessage('');
      setSchemaValue('');
      setCurrentStep(FormStep.BASIC_INFO);
      setCompletedSteps(new Set());
    }
  }, [isOpen, initialCustomField, isEditMode, getDefaultCustomField, showModelConfig]);

  // Invalidate completed steps when relevant fields change in edit mode
  // This prevents users from skipping to later steps with invalid earlier steps
  React.useEffect(() => {
    if (!isEditMode || !isOpen) return;

    // Check if Basic Info step is still valid
    const basicInfoValidation = validateBasicInfo();
    if (!basicInfoValidation.valid) {
      // Invalidate all steps after BASIC_INFO
      setCompletedSteps((prev) => {
        const next = new Set(prev);
        next.delete(FormStep.SCOPE);
        next.delete(FormStep.CONFIGURATION);
        if (showModelConfig) {
          next.delete(FormStep.ADVANCED);
        }
        return next;
      });
    }
  }, [
    customField.name,
    customField.description,
    customField.field_type,
    isDuplicateName,
    isEditMode,
    isOpen,
    showModelConfig,
    validateBasicInfo,
  ]);

  React.useEffect(() => {
    if (!isEditMode || !isOpen) return;

    // Check if Scope step is still valid
    const scopeValidation = validateScope();
    if (!scopeValidation.valid) {
      // Invalidate steps after SCOPE
      setCompletedSteps((prev) => {
        const next = new Set(prev);
        next.delete(FormStep.CONFIGURATION);
        if (showModelConfig) {
          next.delete(FormStep.ADVANCED);
        }
        return next;
      });
    }
  }, [customField.attachments, isEditMode, isOpen, showModelConfig, validateScope]);

  React.useEffect(() => {
    if (!isEditMode || !isOpen) return;

    // Check if Configuration step is still valid
    const configValidation = validateConfiguration();
    if (!configValidation.valid) {
      // Mark CONFIGURATION as incomplete
      setCompletedSteps((prev) => {
        const next = new Set(prev);
        next.delete(FormStep.CONFIGURATION);
        if (showModelConfig) {
          next.delete(FormStep.ADVANCED);
        }
        return next;
      });
    }
  }, [customField, schemaValue, isEditMode, isOpen, showModelConfig, validateConfiguration]);

  const handleClose = useCallback(() => {
    onClose();
    if (!isEditMode) {
      resetForm();
    }
  }, [onClose, isEditMode, resetForm]);

  const handleFieldTypeChange = useCallback(
    (value: CustomFieldType) => {
      setErrorMessage('');
      setCustomField(createFieldOfType(customField, value));

      if (value === CustomFieldType.OBJECT) {
        // Pre-populate with template if schema is empty
        if (!schemaValue || schemaValue.trim() === '') {
          setSchemaValue(DEFAULT_OBJECT_SCHEMA_TEMPLATE);
        }
      } else {
        setSchemaValue('');
      }
    },
    [customField, schemaValue],
  );

  // Create mode attachment management (local state)
  const handleToggleAttachmentCreate = useCallback(
    (scopePayload: CustomFieldAttachmentScopePayload, enabled: boolean) => {
      setCustomField((prev) => ({
        ...prev,
        attachments: (prev.attachments || []).map((att) => {
          const matches =
            att.scope === scopePayload.scope &&
            ((scopePayload.scope === CustomFieldScope.TEAM &&
              att.team_id === scopePayload.team_id) ||
              (scopePayload.scope === CustomFieldScope.TEMPLATE &&
                att.agent_template_id === scopePayload.agent_template_id) ||
              (scopePayload.scope === CustomFieldScope.AGENT &&
                att.agent_id === scopePayload.agent_id));
          return matches ? { ...att, enabled } : att;
        }),
      }));
    },
    [],
  );

  const handleAddAttachmentCreate = useCallback(
    (scopePayload: CustomFieldAttachmentScopePayload) => {
      const newAttachment: CustomFieldAttachmentInfo = {
        enabled: true,
        scope: scopePayload.scope,
        org_id: '',
        ...(scopePayload.scope === CustomFieldScope.TEAM && {
          team_id: scopePayload.team_id,
        }),
        ...(scopePayload.scope === CustomFieldScope.TEMPLATE && {
          agent_template_id: scopePayload.agent_template_id,
        }),
        ...(scopePayload.scope === CustomFieldScope.AGENT && {
          agent_id: scopePayload.agent_id,
        }),
        ...(scopePayload.scope === CustomFieldScope.TEAM && {
          team_name: teamsData?.find((team: any) => team.id === scopePayload.team_id)?.name ?? null,
        }),
      };

      setCustomField((prev) => ({
        ...prev,
        attachments: [...(prev.attachments || []), newAttachment],
      }));
    },
    [teamsData],
  );

  const handleRemoveAttachmentCreate = useCallback(
    (scopePayload: CustomFieldAttachmentScopePayload) => {
      setCustomField((prev) => ({
        ...prev,
        attachments: (prev.attachments || []).filter((att) => {
          const matches =
            att.scope === scopePayload.scope &&
            ((scopePayload.scope === CustomFieldScope.TEAM &&
              att.team_id === scopePayload.team_id) ||
              (scopePayload.scope === CustomFieldScope.TEMPLATE &&
                att.agent_template_id === scopePayload.agent_template_id) ||
              (scopePayload.scope === CustomFieldScope.AGENT &&
                att.agent_id === scopePayload.agent_id));
          return !matches;
        }),
      }));
    },
    [],
  );

  // Create reusable input handlers
  const handleNameChange = useCallback(
    createInputChangeHandler(
      (name) => setCustomField(updateFieldName(customField, name)),
      () => setErrorMessage(''),
    ),
    [customField],
  );

  const handleDescriptionChange = useCallback(
    createInputChangeHandler(
      (description) => setCustomField(updateFieldDescription(customField, description)),
      () => setErrorMessage(''),
    ),
    [customField],
  );

  const handleSchemaChange = useCallback(
    createCodeEditorChangeHandler(setSchemaValue, () => setErrorMessage('')),
    [],
  );

  const handleExamplesChange = useCallback(
    (newExamples: string[]) => {
      setErrorMessage('');
      setCustomField(updateFieldExamples(customField, newExamples));
    },
    [customField],
  );

  const handleExampleInputChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    setNewExampleValue(e.target.value);
  }, []);

  const handleExampleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLInputElement>) => {
      if (e.key !== 'Enter') return;
      e.preventDefault();
      const trimmed = newExampleValue.trim();
      if (!trimmed) return;
      const current = customField.examples || [];
      if (current.length >= 5) return;
      handleExamplesChange([...current, trimmed]);
      setNewExampleValue('');
    },
    [newExampleValue, customField.examples, handleExamplesChange],
  );

  const handleRemoveExampleClick = useCallback(
    (e: React.MouseEvent<HTMLButtonElement>) => {
      const idxAttr = (e.currentTarget as HTMLButtonElement).dataset.index;
      if (idxAttr == null) return;
      const idx = parseInt(idxAttr, 10);
      const current = customField.examples || [];
      const next = current.filter((_, i) => i !== idx);
      handleExamplesChange(next);
    },
    [customField.examples, handleExamplesChange],
  );

  const handleAddExampleClick = useCallback(() => {
    const trimmed = newExampleValue.trim();
    if (!trimmed) return;
    const current = customField.examples || [];
    if (current.length >= 5) return;
    handleExamplesChange([...current, trimmed]);
    setNewExampleValue('');
  }, [newExampleValue, customField.examples, handleExamplesChange]);

  const handleAddSelectorOption = useCallback(() => {
    const trimmed = newSelectorOption.trim();
    if (!trimmed) return;

    if (customField.field_type === CustomFieldType.SELECTOR) {
      const selectorField = customField as SelectorCustomField;
      if (selectorField.options?.includes(trimmed)) {
        toast.error('Option already exists');
        return;
      }
    }

    const updatedField = addSelectorOption(customField, trimmed);
    if (updatedField === customField) {
      toast.error('Option already exists');
      return;
    }

    setCustomField(updatedField);
    setNewSelectorOption('');
  }, [newSelectorOption, customField]);

  const handleRemoveSelectorOption = useCallback(
    (optionToRemove: string) => {
      setCustomField(removeSelectorOption(customField, optionToRemove));
    },
    [customField],
  );

  const handleRemoveSelectorOptionClick = useCallback(
    (e: React.MouseEvent<HTMLButtonElement>) => {
      const value = (e.currentTarget as HTMLButtonElement).dataset.option;
      if (!value) return;
      handleRemoveSelectorOption(value);
    },
    [handleRemoveSelectorOption],
  );

  const handleSelectorOptionInputChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    setNewSelectorOption(e.target.value);
  }, []);

  const handleSelectorOptionKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLInputElement>) => {
      if (e.key !== 'Enter') return;
      e.preventDefault();
      handleAddSelectorOption();
    },
    [handleAddSelectorOption],
  );

  // Model configuration handlers
  const handleModelConfigModeChange = useCallback((mode: string) => {
    if (mode === ModelConfigMode.DEFAULT) {
      setCustomField((prev) => ({
        ...prev,
        llm_model_config: { model: null, reasoning_effort: null },
      }));
    } else {
      // Switch to custom but keep any existing values
      setCustomField((prev) => ({
        ...prev,
        llm_model_config: {
          model: prev.llm_model_config?.model ?? LLMOptions.GPT_5_MINI,
          reasoning_effort: prev.llm_model_config?.reasoning_effort ?? null,
        },
      }));
    }
  }, []);

  const handleModelChange = useCallback((model: string) => {
    setCustomField((prev) => ({
      ...prev,
      llm_model_config: {
        ...(prev.llm_model_config ?? {}),
        model: model,
      },
    }));
  }, []);

  const handleAddFieldToSchema = useCallback(() => {
    const currentSchema = schemaValue
      ? JSON.parse(schemaValue)
      : { type: 'object', properties: {}, required: [] };
    const nextIndex = Object.keys(currentSchema.properties || {}).length + 1;
    const newPropName = `field_${nextIndex}`;
    currentSchema.properties = currentSchema.properties || {};
    currentSchema.properties[newPropName] = { type: 'string', description: '' };
    setSchemaValue(JSON.stringify(currentSchema, null, 2));
  }, [schemaValue]);

  const handleSubmit = useCallback(async () => {
    if (!accessToken) {
      setErrorMessage('Authentication token not found.');
      return;
    }

    // Validate all steps before submitting
    const basicInfoValidation = validateBasicInfo();
    if (!basicInfoValidation.valid) {
      setErrorMessage(basicInfoValidation.error || 'Please fix errors in Basic Information');
      setCurrentStep(FormStep.BASIC_INFO);
      return;
    }

    const scopeValidation = validateScope();
    if (!scopeValidation.valid) {
      setErrorMessage(scopeValidation.error || 'Please fix errors in Scope');
      setCurrentStep(FormStep.SCOPE);
      return;
    }

    const configValidation = validateConfiguration();
    if (!configValidation.valid) {
      setErrorMessage(configValidation.error || 'Please fix errors in Configuration');
      setCurrentStep(FormStep.CONFIGURATION);
      return;
    }

    try {
      let updatedCustomField: CustomField;
      if (customField.field_type === CustomFieldType.OBJECT) {
        const parsedSchema = JSON.parse(schemaValue);
        updatedCustomField = {
          ...customField,
          schema: parsedSchema,
        } as ObjectCustomField;
      } else {
        updatedCustomField = { ...customField };
      }

      setErrorMessage('');

      if (isEditMode && customField.id) {
        const current = (customField.attachments || []).slice();
        const original = (originalAttachmentsRef.current || []).slice();

        const keyFor = (att: CustomFieldAttachmentInfo) => {
          if (att.scope === CustomFieldScope.TEAM) return `TEAM:${att.team_id || ''}`;
          if (att.scope === CustomFieldScope.TEMPLATE)
            return `TEMPLATE:${att.agent_template_id || ''}`;
          if (att.scope === CustomFieldScope.AGENT) return `AGENT:${att.agent_id || ''}`;
          return `${att.scope}`;
        };

        // Convert attachment info to scope payload for API calls
        // Exhaustive switch covers all CustomFieldScope enum values: TEAM, TEMPLATE, AGENT
        const toScopePayload = (
          att: CustomFieldAttachmentInfo,
        ): CustomFieldAttachmentScopePayload => {
          switch (att.scope) {
            case CustomFieldScope.TEAM:
              return {
                scope: CustomFieldScope.TEAM,
                team_id: att.team_id as string,
              };
            case CustomFieldScope.TEMPLATE:
              return {
                scope: CustomFieldScope.TEMPLATE,
                agent_template_id: att.agent_template_id as string,
              };
            case CustomFieldScope.AGENT:
              return {
                scope: CustomFieldScope.AGENT,
                agent_id: att.agent_id as string,
              };
            default:
              // TypeScript exhaustiveness check - should never reach here
              throw new Error(`Unknown scope: ${att.scope}`);
          }
        };

        const originalMap = new Map<string, CustomFieldAttachmentInfo>();
        original.forEach((att) => originalMap.set(keyFor(att), att));
        const currentMap = new Map<string, CustomFieldAttachmentInfo>();
        current.forEach((att) => currentMap.set(keyFor(att), att));

        const additions: CustomFieldAttachmentInfo[] = [];
        const removals: CustomFieldAttachmentInfo[] = [];
        const updates: {
          from: CustomFieldAttachmentInfo;
          to: CustomFieldAttachmentInfo;
        }[] = [];

        current.forEach((att) => {
          const k = keyFor(att);
          const prev = originalMap.get(k);
          if (!prev) {
            additions.push(att);
          } else if ((prev.enabled ?? true) !== (att.enabled ?? true)) {
            updates.push({ from: prev, to: att });
          }
        });

        original.forEach((att) => {
          const k = keyFor(att);
          if (!currentMap.has(k)) {
            removals.push(att);
          }
        });

        const promises: Promise<any>[] = [];
        for (const att of additions) {
          promises.push(
            addAttachmentMutation.mutateAsync({
              customFieldId: customField.id,
              scopePayload: toScopePayload(att),
              enabled: att.enabled ?? true,
              silent: true,
            }),
          );
        }
        for (const { to } of updates) {
          promises.push(
            updateAttachmentMutation.mutateAsync({
              customFieldId: customField.id,
              scopePayload: toScopePayload(to),
              enabled: to.enabled ?? true,
              silent: true,
            }),
          );
        }
        for (const att of removals) {
          promises.push(
            deleteAttachmentMutation.mutateAsync({
              customFieldId: customField.id,
              scopePayload: toScopePayload(att),
              silent: true,
            }),
          );
        }

        if (promises.length > 0) {
          await Promise.all(promises);
        }

        const prev = originalDefinitionRef.current;

        // Build current definition based on field type
        const curr: typeof prev = {
          name: updatedCustomField.name,
          description: updatedCustomField.description,
          field_type: updatedCustomField.field_type,
          llm_model_config: updatedCustomField.llm_model_config,
          premium_system_prompt: updatedCustomField.premium_system_prompt,
          premium_user_message: updatedCustomField.premium_user_message,
          is_message_level: updatedCustomField.is_message_level,
          is_computed: updatedCustomField.is_computed,
        };

        // Add type-specific properties
        if (updatedCustomField.field_type === CustomFieldType.STRING) {
          curr.examples = (updatedCustomField as StandardCustomField).examples;
        } else if (updatedCustomField.field_type === CustomFieldType.SELECTOR) {
          curr.options = (updatedCustomField as SelectorCustomField).options;
        } else if (updatedCustomField.field_type === CustomFieldType.OBJECT) {
          curr.schema = (updatedCustomField as ObjectCustomField).schema;
        }

        // Check if metadata has changed
        const metadataChanged =
          !prev ||
          prev.name !== curr.name ||
          prev.description !== curr.description ||
          prev.field_type !== curr.field_type ||
          JSON.stringify(prev.examples || []) !== JSON.stringify(curr.examples || []) ||
          JSON.stringify(prev.options || []) !== JSON.stringify(curr.options || []) ||
          JSON.stringify(prev.schema || null) !== JSON.stringify(curr.schema || null) ||
          JSON.stringify(prev.llm_model_config || null) !==
            JSON.stringify(curr.llm_model_config || null) ||
          (prev.premium_system_prompt ?? '') !== (curr.premium_system_prompt ?? '') ||
          (prev.premium_user_message ?? '') !== (curr.premium_user_message ?? '') ||
          (prev.is_message_level ?? false) !== (curr.is_message_level ?? false) ||
          (prev.is_computed ?? false) !== (curr.is_computed ?? false);

        if (!metadataChanged) {
          toast.success('Custom field updated');
          onSuccess();
          return;
        }
      }

      onSubmit(updatedCustomField);
    } catch (error) {
      const errorMessage =
        error instanceof Error
          ? error.message
          : `Failed to ${isEditMode ? 'update' : 'add'} custom field`;
      setErrorMessage(errorMessage);
    }
  }, [
    customField,
    accessToken,
    onSubmit,
    isEditMode,
    schemaValue,
    addAttachmentMutation,
    updateAttachmentMutation,
    deleteAttachmentMutation,
    existingFields,
    validateBasicInfo,
    validateScope,
    validateConfiguration,
    onSuccess,
  ]);

  const dialogTitle = isEditMode ? 'Edit Custom Field' : 'Create Custom Field';

  // Memoize examples badges to prevent unnecessary re-renders
  const examplesBadges = useMemo(() => {
    if ((customField.examples?.length ?? 0) === 0) {
      return (
        <BodySmall isSecondary={true} className="my-auto">
          No examples yet. Add your first example below.
        </BodySmall>
      );
    }
    return customField.examples!.map((example, idx) => (
      <Badge
        key={`${example}-${idx}`}
        variant="outline"
        className="px-2.5 py-1.5 flex items-center gap-1.5 bg-green-500/10 text-green-400 hover:bg-green-500/20 border-green-500/20"
      >
        <span>{example}</span>
        <button
          type="button"
          data-index={idx}
          onClick={handleRemoveExampleClick}
          className="text-green-400/60 hover:text-green-300 transition-colors"
          aria-label={`Remove ${example}`}
        >
          <X className="h-3 w-3" />
        </button>
      </Badge>
    ));
  }, [customField.examples, handleRemoveExampleClick]);

  // Memoize selector options badges to prevent unnecessary re-renders
  const selectorOptionsBadges = useMemo(() => {
    const selectorField = customField as SelectorCustomField;
    if ((selectorField.options?.length ?? 0) === 0) {
      return (
        <BodySmall isSecondary={true} className="my-auto">
          No options yet. Add your first option below.
        </BodySmall>
      );
    }
    return selectorField.options!.map((option) => (
      <Badge
        key={option}
        variant="outline"
        className="px-2.5 py-1.5 flex items-center gap-1.5 bg-blue-500/10 text-blue-400 hover:bg-blue-500/20 border-blue-500/20"
      >
        <span>{option}</span>
        <button
          type="button"
          data-option={option}
          onClick={handleRemoveSelectorOptionClick}
          className="text-blue-400/60 hover:text-blue-300 transition-colors"
          aria-label={`Remove ${option}`}
        >
          <X className="h-3 w-3" />
        </button>
      </Badge>
    ));
  }, [customField, handleRemoveSelectorOptionClick]);

  // Render step content
  const renderStepContent = () => {
    switch (currentStep) {
      case FormStep.BASIC_INFO:
        return (
          <div className="space-y-6">
            <div>
              <Body>Field name *</Body>
              <BodySmall isSecondary={true} className="mb-2">
                Unique internal identifier in snake_case
              </BodySmall>
              <Input
                id="fieldName"
                placeholder="e.g. order_id, customer_feedback_score"
                value={customField.name}
                onChange={handleNameChange}
                required
                className={
                  isDuplicateName ? 'border-destructive focus-visible:ring-destructive' : ''
                }
              />
              {isDuplicateName && (
                <BodySmall className="mt-1.5 text-destructive flex items-center gap-1.5">
                  <X className="h-3.5 w-3.5" />A custom field with the name "{customField.name}"
                  already exists
                </BodySmall>
              )}
            </div>
            <div>
              <Body>Description *</Body>
              <BodySmall isSecondary={true} className="mb-2">
                Explain what this custom field is for (min 10 characters)
              </BodySmall>
              <Input
                id="description"
                placeholder="e.g. The unique identifier for customer orders"
                value={customField.description}
                onChange={handleDescriptionChange}
                required
              />
            </div>
            <div>
              <Body>Field type *</Body>
              <BodySmall isSecondary={true} className="mb-2">
                Determines the kind of data this field will store
              </BodySmall>
              <Select value={customField.field_type} onValueChange={handleFieldTypeChange}>
                <SelectTrigger className="bg-background-secondary">
                  <SelectValue placeholder="Select field type" />
                </SelectTrigger>
                <SelectContent>
                  {customFieldTypesList.map((field: { value: CustomFieldType; label: string }) => (
                    <SelectItem key={field.value} value={field.value}>
                      {field.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="flex items-center justify-between p-4 border border-border/40 rounded-lg bg-muted/20">
              <div className="space-y-1 flex-1">
                <Body>Computed field</Body>
                <BodySmall isSecondary={true}>
                  Toggle on to skip LLM extraction and populate this field manually in
                  post-conversation code.
                </BodySmall>
              </div>
              <Switch
                checked={customField.is_computed ?? false}
                onCheckedChange={(checked) => {
                  setCustomField((prev) => ({
                    ...prev,
                    is_computed: checked,
                  }));
                }}
              />
            </div>
          </div>
        );

      case FormStep.SCOPE:
        return (
          <div className="space-y-4">
            <div>
              <Body className="text-base">Where should this field be available?</Body>
              <BodySmall isSecondary={true}>
                Define the scope where this custom field can be used
              </BodySmall>
            </div>
            {Array.isArray(customField.attachments) && (
              <AttachmentManager
                customFieldId={customField.id}
                attachments={customField.attachments}
                onToggleAttachment={handleToggleAttachmentCreate}
                onAddAttachment={handleAddAttachmentCreate}
                onRemoveAttachment={handleRemoveAttachmentCreate}
                disabled={isMember}
                switchesDisabled={isCustomFieldArchived(customField)}
              />
            )}
          </div>
        );

      case FormStep.CONFIGURATION:
        return (
          <div
            className={cn(
              'h-full flex flex-col min-h-0',
              customField.field_type === CustomFieldType.OBJECT ? '' : 'space-y-6',
            )}
          >
            {customField.field_type === CustomFieldType.STRING && (
              <div>
                <Body>Examples (Optional)</Body>
                <BodySmall isSecondary={true} className="mb-2">
                  Add example values to help users understand the expected format
                </BodySmall>
                <div className="space-y-3">
                  <div className="flex flex-wrap gap-2 bg-muted/40 rounded-md px-3 py-3 min-h-[48px]">
                    {examplesBadges}
                  </div>
                  <div className="flex items-center gap-2">
                    <Input
                      placeholder="Add example"
                      value={newExampleValue}
                      onChange={handleExampleInputChange}
                      onKeyDown={handleExampleKeyDown}
                    />
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={handleAddExampleClick}
                    >
                      <Plus className="h-4 w-4 mr-1" />
                      Add
                    </Button>
                  </div>
                </div>
              </div>
            )}

            {customField.field_type === CustomFieldType.SELECTOR && (
              <div>
                <Body>Selector options *</Body>
                <BodySmall isSecondary={true} className="mb-2">
                  Define the options for the selector field
                </BodySmall>
                <div className="space-y-3">
                  <div className="flex flex-wrap gap-2 bg-muted/40 rounded-md px-3 py-3 min-h-[48px]">
                    {selectorOptionsBadges}
                  </div>
                  <div className="flex items-center gap-2">
                    <Input
                      placeholder="Add option"
                      value={newSelectorOption}
                      onChange={handleSelectorOptionInputChange}
                      onKeyDown={handleSelectorOptionKeyDown}
                    />
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={handleAddSelectorOption}
                    >
                      <Plus className="h-4 w-4 mr-1" />
                      Add
                    </Button>
                  </div>
                </div>
              </div>
            )}

            {customField.field_type === CustomFieldType.OBJECT && (
              <div className="flex flex-col min-h-0 h-full space-y-4">
                {/* Header with compact toggle */}
                <div className="flex items-center justify-between">
                  <div>
                    <Body>JSON Schema *</Body>
                    <BodySmall isSecondary={true}>
                      Define the structure for this object field
                    </BodySmall>
                  </div>
                  <div className="inline-flex items-center gap-0.5 p-0.5 bg-muted/40 rounded-md border border-border/40">
                    <button
                      type="button"
                      onClick={handleClickBuilderMode}
                      className={cn(
                        'flex items-center gap-1.5 px-2.5 py-1 rounded text-xs font-medium transition-all',
                        schemaEditorMode === SchemaEditorMode.BUILDER
                          ? 'bg-blue-500 text-white shadow-sm'
                          : 'text-muted-foreground hover:text-foreground hover:bg-muted/60',
                      )}
                    >
                      <Blocks className="h-3 w-3" />
                      Builder
                    </button>
                    <button
                      type="button"
                      onClick={handleClickJsonMode}
                      className={cn(
                        'flex items-center gap-1.5 px-2.5 py-1 rounded text-xs font-medium transition-all',
                        schemaEditorMode === SchemaEditorMode.JSON
                          ? 'bg-blue-500 text-white shadow-sm'
                          : 'text-muted-foreground hover:text-foreground hover:bg-muted/60',
                      )}
                    >
                      <Code className="h-3 w-3" />
                      JSON
                    </button>
                  </div>
                </div>

                {/* Two-column layout with visual sync */}
                <div className="flex gap-6 h-0 flex-1 min-h-0">
                  {/* Left: Editor/Builder */}
                  <div className="flex flex-col min-h-0 basis-0 grow space-y-3 min-w-0">
                    <div className="flex items-center justify-between flex-none">
                      <BodySmall className="text-muted-foreground font-semibold tracking-wide uppercase text-[10px]">
                        {schemaEditorMode === SchemaEditorMode.BUILDER
                          ? 'Build Schema'
                          : 'JSON Editor'}
                      </BodySmall>
                      {schemaEditorMode === SchemaEditorMode.BUILDER && (
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={handleAddFieldToSchema}
                          className="h-7 px-2 text-xs"
                        >
                          <Plus className="h-3 w-3 mr-1" />
                          Add Field
                        </Button>
                      )}
                    </div>
                    <div className="h-0 flex-1 min-h-0 w-full rounded-lg overflow-auto border border-border/60 bg-muted/20 shadow-sm">
                      {schemaEditorMode === SchemaEditorMode.JSON ? (
                        <div className="h-full min-h-0">
                          <CodeEditor
                            value={schemaValue}
                            onChange={handleSchemaChange}
                            language="json-schema"
                            className="h-full"
                            placeholder="Enter JSON schema..."
                          />
                        </div>
                      ) : (
                        <SchemaBuilder
                          schemaValue={schemaValue}
                          setSchemaValue={setSchemaValue}
                          expanded={expandedSchemaProps}
                          setExpanded={setExpandedSchemaProps}
                        />
                      )}
                    </div>
                  </div>

                  {/* Right: Live Preview (always visible) */}
                  <div className="flex flex-col min-h-0 basis-0 grow space-y-3 min-w-0">
                    <div className="flex items-center gap-2">
                      <div className="h-1.5 w-1.5 rounded-full bg-green-500 animate-pulse" />
                      <BodySmall className="text-muted-foreground font-semibold tracking-wide uppercase text-[10px]">
                        Live Preview
                      </BodySmall>
                    </div>
                    <div className="h-0 flex-1 min-h-0 rounded-lg overflow-auto border border-border/60 bg-muted/10 shadow-sm">
                      <div className="p-4">
                        {schemaValue?.trim() ? (
                          <JsonSchemaViewer schema={schemaValue} />
                        ) : (
                          <div className="flex flex-col items-center justify-center h-[380px] text-center space-y-3">
                            <div className="w-16 h-16 rounded-full bg-muted/60 flex items-center justify-center">
                              <svg
                                className="h-8 w-8 text-muted-foreground/40"
                                fill="none"
                                viewBox="0 0 24 24"
                                stroke="currentColor"
                              >
                                <path
                                  strokeLinecap="round"
                                  strokeLinejoin="round"
                                  strokeWidth={1.5}
                                  d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"
                                />
                                <path
                                  strokeLinecap="round"
                                  strokeLinejoin="round"
                                  strokeWidth={1.5}
                                  d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"
                                />
                              </svg>
                            </div>
                            <div>
                              <BodySmall className="font-medium text-muted-foreground">
                                Preview empty
                              </BodySmall>
                              <BodySmall isSecondary={true} className="text-xs mt-1">
                                Schema structure will appear here
                              </BodySmall>
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {(customField.field_type === CustomFieldType.NUMBER ||
              customField.field_type === CustomFieldType.BOOLEAN) && (
              <div className="flex items-center justify-center p-12 border-2 border-dashed border-muted-foreground/25 rounded-lg bg-muted/20">
                <div className="text-center space-y-2">
                  <Body className="text-muted-foreground">No additional configuration needed</Body>
                  <BodySmall isSecondary={true}>
                    {customField.field_type === CustomFieldType.NUMBER
                      ? 'This field will accept numeric values'
                      : 'This field will accept true/false values'}
                  </BodySmall>
                </div>
              </div>
            )}
          </div>
        );

      case FormStep.ADVANCED:
        return (
          <div className="space-y-6">
            <div className="flex items-center justify-between p-4 border border-border/40 rounded-lg bg-muted/20">
              <div className="space-y-1 flex-1">
                <Body>Message-level evaluation</Body>
                <BodySmall isSecondary={true}>
                  Evaluate this field per assistant message instead of per conversation. Useful for
                  metrics like groundedness.
                </BodySmall>
              </div>
              <Switch
                checked={customField.is_message_level ?? false}
                onCheckedChange={(checked) => {
                  setCustomField((prev) => ({
                    ...prev,
                    is_message_level: checked,
                  }));
                }}
              />
            </div>
            <div>
              <Body>Model configuration (optional)</Body>
              <BodySmall isSecondary={true} className="mb-1">
                Choose a custom model and prompt for evaluation. If left as default, we'll use our
                internal choice.
              </BodySmall>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="space-y-2">
                <Body>Mode</Body>
                <BodySmall isSecondary={true} className="mb-2">
                  Use our default model or choose a custom model for field extraction
                </BodySmall>
                <Select
                  value={
                    (customField.llm_model_config?.model ?? null)
                      ? ModelConfigMode.CUSTOM
                      : ModelConfigMode.DEFAULT
                  }
                  onValueChange={handleModelConfigModeChange}
                >
                  <SelectTrigger className="bg-background-secondary">
                    <SelectValue placeholder="Select mode" />
                  </SelectTrigger>
                  <SelectContent>
                    {MODEL_CONFIG_MODE_OPTIONS.map((option) => (
                      <SelectItem key={option.value} value={option.value}>
                        {option.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              {(customField.llm_model_config?.model ?? null) && (
                <div className="space-y-2">
                  <Body>Model</Body>
                  <BodySmall isSecondary={true} className="mb-2">
                    Select the AI model to use for extracting this custom field
                  </BodySmall>
                  <Select
                    value={customField.llm_model_config?.model ?? LLMOptions.GPT_5_MINI}
                    onValueChange={handleModelChange}
                  >
                    <SelectTrigger className="bg-background-secondary">
                      <SelectValue placeholder="Select model" />
                    </SelectTrigger>
                    <SelectContent>
                      {CUSTOM_FIELD_MODELS.map((model) => (
                        <SelectItem key={model.value} value={model.value}>
                          {model.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              )}
              {(customField.llm_model_config?.model ?? null) && (
                <div className="space-y-2">
                  <Body>Reasoning effort (optional)</Body>
                  <BodySmall isSecondary={true} className="mb-2">
                    Control how much computational effort the model uses for extraction
                  </BodySmall>
                  <Select
                    value={customField.llm_model_config?.reasoning_effort ?? ReasoningEffort.NONE}
                    onValueChange={(val) => {
                      setCustomField((prev) => ({
                        ...prev,
                        llm_model_config: {
                          ...(prev.llm_model_config ?? {}),
                          reasoning_effort: val as ReasoningEffort,
                        },
                      }));
                    }}
                  >
                    <SelectTrigger className="bg-background-secondary">
                      <SelectValue placeholder="Select reasoning effort" />
                    </SelectTrigger>
                    <SelectContent>
                      {REASONING_EFFORT_OPTIONS.map((option) => (
                        <SelectItem key={option.value} value={option.value}>
                          {option.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              )}
            </div>
            {(customField.llm_model_config?.model ?? null) && (
              <>
                <div className="space-y-2 p-3 rounded-md border border-border bg-background-secondary/50">
                  <BodySmall isSecondary={true}>
                    <strong>Available variables for prompts:</strong>
                    {customField.is_message_level ? (
                      <>
                        {' '}
                        <code className="px-1.5 py-0.5 rounded bg-muted text-xs font-mono">{`{{conv_history}}`}</code>{' '}
                        for full conversation,{' '}
                        <code className="px-1.5 py-0.5 rounded bg-muted text-xs font-mono">{`{{injected_knowledge}}`}</code>{' '}
                        for KB content (message-level only).
                      </>
                    ) : (
                      <>
                        {' '}
                        <code className="px-1.5 py-0.5 rounded bg-muted text-xs font-mono">{`{{conv_history}}`}</code>{' '}
                        for full conversation.
                      </>
                    )}
                  </BodySmall>
                </div>
                <div className="space-y-2">
                  <Body>System prompt (optional)</Body>
                  <BodySmall isSecondary={true} className="mb-2">
                    Provide custom instructions for how the AI should extract this field from
                    conversations.
                  </BodySmall>
                  <textarea
                    className="w-full min-h-[100px] rounded-md border border-border bg-background-secondary px-3 py-2 text-sm"
                    placeholder="Add custom instructions for evaluation..."
                    value={customField.premium_system_prompt ?? ''}
                    onChange={(e) => {
                      const val = e.target.value;
                      setCustomField((prev) => ({
                        ...prev,
                        premium_system_prompt: val,
                      }));
                    }}
                  />
                </div>
                <div className="space-y-2">
                  <Body>User message (optional)</Body>
                  <BodySmall isSecondary={true} className="mb-2">
                    Provide the user message content for field extraction.
                  </BodySmall>
                  <textarea
                    className="w-full min-h-[100px] rounded-md border border-border bg-background-secondary px-3 py-2 text-sm"
                    placeholder="Add custom user message for evaluation..."
                    value={customField.premium_user_message ?? ''}
                    onChange={(e) => {
                      const val = e.target.value;
                      setCustomField((prev) => ({
                        ...prev,
                        premium_user_message: val,
                      }));
                    }}
                  />
                </div>
              </>
            )}
          </div>
        );

      default:
        return null;
    }
  };

  // Determine button text and state
  const isLastStep = showModelConfig
    ? currentStep === FormStep.ADVANCED
    : currentStep === FormStep.CONFIGURATION;
  const nextButtonText = isLastStep ? (isEditMode ? 'Save Changes' : 'Create Field') : 'Next';
  const canProceed = useMemo(() => {
    switch (currentStep) {
      case FormStep.BASIC_INFO:
        return validateBasicInfo().valid;
      case FormStep.SCOPE:
        return validateScope().valid;
      case FormStep.CONFIGURATION:
        return validateConfiguration().valid;
      case FormStep.ADVANCED:
        return true; // Model config is optional
      default:
        return false;
    }
  }, [currentStep, validateBasicInfo, validateScope, validateConfiguration]);

  return (
    <Dialog open={isOpen} onOpenChange={handleClose}>
      <DialogContent
        className={cn(
          'h-[90vh] flex flex-col transition-all duration-300 ease-in-out',
          currentStep === FormStep.CONFIGURATION &&
            customField.field_type === CustomFieldType.OBJECT
            ? 'sm:max-w-[1200px]'
            : 'sm:max-w-[900px]',
        )}
      >
        <DialogHeader className="border-b pb-4 flex-shrink-0">
          <DialogTitle className="text-xl mb-4">{dialogTitle}</DialogTitle>
          <StepIndicator
            currentStep={currentStep}
            totalSteps={totalSteps}
            onStepClick={handleStepClick}
            completedSteps={completedSteps}
          />
          {errorMessage && (
            <div className="mt-3 p-3 bg-red-500/10 border border-red-500/20 rounded-md">
              <p className="text-sm text-red-500">{errorMessage}</p>
            </div>
          )}
        </DialogHeader>

        <div
          className={cn(
            'flex-1 min-h-0 py-6 px-1 transition-all duration-300 ease-in-out overflow-y-auto',
          )}
        >
          <div className="transition-all duration-300 ease-in-out transform">
            {renderStepContent()}
          </div>
        </div>

        <DialogFooter className="border-t pt-4 flex-shrink-0">
          <div className="flex items-center justify-between w-full">
            <Button
              variant="outline"
              onClick={currentStep === FormStep.BASIC_INFO ? handleClose : handleBack}
            >
              {currentStep === FormStep.BASIC_INFO ? 'Cancel' : 'Back'}
            </Button>
            <Button
              onClick={isLastStep ? handleSubmit : handleNext}
              disabled={isMember || !canProceed}
            >
              {nextButtonText}
            </Button>
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default CustomFieldDialog;
