import { useCallback, useMemo, useRef } from 'react';
import {
  CustomField,
  CustomFieldAttachmentInfo,
  CustomFieldAttachmentScopePayload,
  AttachmentOperation,
  CustomFieldScope,
} from '../types';
import {
  createScopePayload,
  getAttachmentKey,
  sortAttachmentsByHierarchy,
} from '../utils/scopeUtils';

interface AttachmentOperationsResult {
  handleToggleAttachment: (
    scopePayload: CustomFieldAttachmentScopePayload,
    enabled: boolean,
  ) => void;
  handleAddAttachment: (scopePayload: CustomFieldAttachmentScopePayload) => void;
  handleRemoveAttachment: (scopePayload: CustomFieldAttachmentScopePayload) => void;
  existingScopes: Set<string>;
  sortedAttachments: CustomFieldAttachmentInfo[];
  computeAttachmentDiffs: () => {
    additions: CustomFieldAttachmentInfo[];
    removals: CustomFieldAttachmentInfo[];
    updates: { from: CustomFieldAttachmentInfo; to: CustomFieldAttachmentInfo }[];
  } | null;
}

interface UseAttachmentOperationsProps {
  customField: CustomField;
  setCustomField: React.Dispatch<React.SetStateAction<CustomField>>;
  originalAttachmentsRef?: React.MutableRefObject<CustomFieldAttachmentInfo[] | null>;
  isEditMode?: boolean;
  enrichmentData?: {
    teams?: Array<{ id: string; name: string }>;
    agents?: Array<{ id: string; name: string }>;
  };
}

/**
 * Custom hook for managing attachment operations in create/edit modes
 */
export const useAttachmentOperations = ({
  customField,
  setCustomField,
  originalAttachmentsRef,
  isEditMode = false,
  enrichmentData,
}: UseAttachmentOperationsProps): AttachmentOperationsResult => {
  // Generate existing scopes set for validation
  const existingScopes = useMemo(() => {
    const scopes = new Set<string>();
    const attachments = sortAttachmentsByHierarchy(customField.attachments || []);

    attachments.forEach((att) => {
      scopes.add(getAttachmentKey(att));
    });

    return scopes;
  }, [customField.attachments]);

  // Sort attachments by hierarchy
  const sortedAttachments = useMemo(() => {
    return sortAttachmentsByHierarchy(customField.attachments || []);
  }, [customField.attachments]);

  // Handle toggling attachment enabled state
  const handleToggleAttachment = useCallback(
    (scopePayload: CustomFieldAttachmentScopePayload, enabled: boolean) => {
      setCustomField((prev) => ({
        ...prev,
        attachments: (prev.attachments || []).map((att) => {
          const matches = attachmentMatches(att, scopePayload);
          return matches ? { ...att, enabled } : att;
        }),
      }));
    },
    [setCustomField],
  );

  // Handle adding new attachment
  const handleAddAttachment = useCallback(
    (scopePayload: CustomFieldAttachmentScopePayload) => {
      // Check if this scope already exists
      const newAttachmentKey = getAttachmentKey(createNewAttachment(scopePayload, enrichmentData));
      if (existingScopes.has(newAttachmentKey)) {
        console.warn(`Attachment with scope ${newAttachmentKey} already exists`);
        return;
      }

      const newAttachment: CustomFieldAttachmentInfo = createNewAttachment(
        scopePayload,
        enrichmentData,
      );

      setCustomField((prev) => ({
        ...prev,
        attachments: [...(prev.attachments || []), newAttachment],
      }));
    },
    [setCustomField, enrichmentData, existingScopes],
  );

  // Handle removing attachment
  const handleRemoveAttachment = useCallback(
    (scopePayload: CustomFieldAttachmentScopePayload) => {
      setCustomField((prev) => ({
        ...prev,
        attachments: (prev.attachments || []).filter((att) => {
          return !attachmentMatches(att, scopePayload);
        }),
      }));
    },
    [setCustomField],
  );

  // Compute attachment diffs for edit mode
  const computeAttachmentDiffs = useCallback(() => {
    if (!isEditMode || !originalAttachmentsRef?.current) {
      return null;
    }

    const current = customField.attachments || [];
    const original = originalAttachmentsRef.current;

    const originalMap = new Map<string, CustomFieldAttachmentInfo>();
    original.forEach((att) => originalMap.set(getAttachmentKey(att), att));

    const currentMap = new Map<string, CustomFieldAttachmentInfo>();
    current.forEach((att) => currentMap.set(getAttachmentKey(att), att));

    const additions: CustomFieldAttachmentInfo[] = [];
    const removals: CustomFieldAttachmentInfo[] = [];
    const updates: { from: CustomFieldAttachmentInfo; to: CustomFieldAttachmentInfo }[] = [];

    // Find additions and updates
    current.forEach((att) => {
      const key = getAttachmentKey(att);
      const prev = originalMap.get(key);

      if (!prev) {
        additions.push(att);
      } else if ((prev.enabled ?? true) !== (att.enabled ?? true)) {
        updates.push({ from: prev, to: att });
      }
    });

    // Find removals
    original.forEach((att) => {
      const key = getAttachmentKey(att);
      if (!currentMap.has(key)) {
        removals.push(att);
      }
    });

    return { additions, removals, updates };
  }, [isEditMode, customField.attachments, originalAttachmentsRef]);

  return {
    handleToggleAttachment,
    handleAddAttachment,
    handleRemoveAttachment,
    existingScopes,
    sortedAttachments,
    computeAttachmentDiffs,
  };
};

/**
 * Helper function to check if attachment matches scope payload
 */
const attachmentMatches = (
  att: CustomFieldAttachmentInfo,
  scopePayload: CustomFieldAttachmentScopePayload,
): boolean => {
  if (att.scope !== scopePayload.scope) return false;

  switch (scopePayload.scope) {
    case CustomFieldScope.TEAM:
      return att.team_id === scopePayload.team_id;
    case CustomFieldScope.TEMPLATE:
      return att.agent_template_id === scopePayload.agent_template_id;
    case CustomFieldScope.AGENT:
      return att.agent_id === scopePayload.agent_id;
    default:
      return false;
  }
};

/**
 * Helper function to create new attachment with enriched data
 */
const createNewAttachment = (
  scopePayload: CustomFieldAttachmentScopePayload,
  enrichmentData?: {
    teams?: Array<{ id: string; name: string }>;
    agents?: Array<{ id: string; name: string }>;
  },
): CustomFieldAttachmentInfo => {
  const baseAttachment: CustomFieldAttachmentInfo = {
    enabled: true,
    scope: scopePayload.scope,
    org_id: '', // Will be set by backend
  };

  switch (scopePayload.scope) {
    case CustomFieldScope.TEAM: {
      const team = enrichmentData?.teams?.find((t) => t.id === scopePayload.team_id);
      return {
        ...baseAttachment,
        team_id: scopePayload.team_id,
        team_name: team?.name || null,
      };
    }
    case CustomFieldScope.TEMPLATE: {
      return {
        ...baseAttachment,
        agent_template_id: scopePayload.agent_template_id,
      };
    }
    case CustomFieldScope.AGENT: {
      const agent = enrichmentData?.agents?.find((a) => a.id === scopePayload.agent_id);
      return {
        ...baseAttachment,
        agent_id: scopePayload.agent_id,
        agent_name: agent?.name || null,
      };
    }
    default:
      return baseAttachment;
  }
};
