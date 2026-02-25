import {
  CustomFieldScope,
  CustomFieldAttachmentInfo,
  CustomFieldAttachmentScopePayload,
  UserAccessContext,
  SCOPE_HIERARCHY_ORDER,
  SCOPE_FIELD_MAPPING,
  CustomField,
} from './../types';

/**
 * Creates a scope payload from attachment info with proper validation
 */
export const createScopePayload = (
  att: CustomFieldAttachmentInfo,
): CustomFieldAttachmentScopePayload => {
  switch (att.scope) {
    case CustomFieldScope.TEAM:
      if (!att.team_id || typeof att.team_id !== 'string') {
        throw new Error(`team_id is required for TEAM scope but got: ${typeof att.team_id}`);
      }
      return { scope: CustomFieldScope.TEAM, team_id: att.team_id };

    case CustomFieldScope.TEMPLATE:
      if (!att.agent_template_id || typeof att.agent_template_id !== 'string') {
        throw new Error(
          `agent_template_id is required for TEMPLATE scope but got: ${typeof att.agent_template_id}`,
        );
      }
      return {
        scope: CustomFieldScope.TEMPLATE,
        agent_template_id: att.agent_template_id,
      };

    case CustomFieldScope.AGENT:
      if (!att.agent_id || typeof att.agent_id !== 'string') {
        throw new Error(`agent_id is required for AGENT scope but got: ${typeof att.agent_id}`);
      }
      return { scope: CustomFieldScope.AGENT, agent_id: att.agent_id };

    default:
      throw new Error(`Invalid scope: ${att.scope}`);
  }
};

/**
 * Builds scope payload for API requests with validation
 */
export const buildScopePayload = (
  defaultTeamId: string | undefined,
  explicitScope: CustomFieldAttachmentScopePayload | null | undefined,
): Record<string, string> => {
  if (!explicitScope) {
    if (!defaultTeamId) {
      throw new Error('team_id is required - org-level scope is no longer supported');
    }
    return { team_id: defaultTeamId };
  }

  switch (explicitScope.scope) {
    case CustomFieldScope.TEAM:
      if (!explicitScope.team_id) {
        throw new Error('team_id is required for TEAM scope');
      }
      return { team_id: explicitScope.team_id };
    case CustomFieldScope.TEMPLATE:
      if (!explicitScope.agent_template_id) {
        throw new Error('agent_template_id is required for TEMPLATE scope');
      }
      return { agent_template_id: explicitScope.agent_template_id };
    case CustomFieldScope.AGENT:
      if (!explicitScope.agent_id) {
        throw new Error('agent_id is required for AGENT scope');
      }
      return { agent_id: explicitScope.agent_id };
    default:
      throw new Error(`Unknown scope: ${explicitScope.scope}`);
  }
};

/**
 * Determines if a user has access to a custom field based on attachments
 */
export const hasCustomFieldAccess = (
  customField: CustomField,
  userContext: UserAccessContext,
): boolean => {
  if (!customField.attachments?.length) return false;

  return customField.attachments.some((att) => {
    if (!att.enabled) return false;

    switch (att.scope) {
      case CustomFieldScope.TEAM:
        return att.team_id === userContext.teamId;
      case CustomFieldScope.TEMPLATE:
        return userContext.teamAgentIds.has(att.agent_template_id || '');
      case CustomFieldScope.AGENT:
        // For agent scope, we might need more specific logic
        // For now, allowing org admins and checking if agent belongs to user's accessible agents
        return userContext.isOrgAdmin || userContext.teamAgentIds.has(att.agent_id || '');
      default:
        return false;
    }
  });
};

/**
 * Generates a unique key for an attachment based on scope and identifiers
 */
export const getAttachmentKey = (att: CustomFieldAttachmentInfo): string => {
  switch (att.scope) {
    case CustomFieldScope.TEAM:
      return `TEAM:${att.team_id || ''}`;
    case CustomFieldScope.TEMPLATE:
      return `TEMPLATE:${att.agent_template_id || ''}`;
    case CustomFieldScope.AGENT:
      return `AGENT:${att.agent_id || ''}`;
    default:
      return `${att.scope}`;
  }
};

/**
 * Sorts attachments by hierarchy order (TEAM -> TEMPLATE -> AGENT)
 */
export const sortAttachmentsByHierarchy = (
  attachments: CustomFieldAttachmentInfo[],
): CustomFieldAttachmentInfo[] => {
  return [...attachments].sort((a, b) => {
    return (
      (SCOPE_HIERARCHY_ORDER[a.scope] || Number.MAX_SAFE_INTEGER) -
      (SCOPE_HIERARCHY_ORDER[b.scope] || Number.MAX_SAFE_INTEGER)
    );
  });
};

/**
 * Gets display information for an attachment scope
 */
export const getScopeDisplayInfo = (
  att: CustomFieldAttachmentInfo,
): { label: string; sublabel?: string } => {
  switch (att.scope) {
    case CustomFieldScope.TEAM:
      return {
        label: att.team_name || att.team_id || 'Unknown',
        sublabel: 'Team',
      };
    case CustomFieldScope.TEMPLATE:
      return {
        label: att.agent_name || att.agent_template_id || 'Unknown',
        sublabel: 'Agent Template',
      };
    case CustomFieldScope.AGENT:
      return {
        label: att.agent_version_label || att.agent_id || 'Unknown',
        sublabel: 'Agent',
      };
    default:
      return { label: att.scope || 'Unknown' };
  }
};

/**
 * Checks if a user can edit a custom field based on scope permissions
 */
export const canEditCustomField = (
  customField: CustomField,
  userContext: { isOrgAdmin: boolean; isMember: boolean },
): boolean => {
  if (userContext.isMember) return false;
  // With org-scope removed, admins and non-members can edit any custom field
  return true;
};

/**
 * Validates custom field data before submission
 */
export const validateCustomField = (customField: CustomField): string | null => {
  if (!customField.name) {
    return 'Field name is required.';
  }

  if (!/^[a-z][a-z0-9_]*$/.test(customField.name)) {
    return 'Field name must be in snake case (e.g. customer_order_id).';
  }

  if (customField.name.length < 3) {
    return 'Field name must be at least 3 characters long.';
  }

  if (!customField.description || customField.description.length < 10) {
    return 'Description must be at least 10 characters long.';
  }

  if (!customField.attachments?.length) {
    return 'At least one scope attachment is required.';
  }

  const enabledAttachments = customField.attachments.filter((att) => att.enabled);
  if (enabledAttachments.length === 0) {
    return 'At least one attachment must be enabled.';
  }

  return null;
};
