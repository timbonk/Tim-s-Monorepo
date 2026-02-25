import { SERVER_ROUTES } from '@/app/routes';
import {
  CustomField,
  SelectorCustomField,
  ObjectCustomField,
  CustomFieldAttachmentScopePayload,
  CustomFieldType,
  CustomFieldScope,
  CustomFieldStatus,
  CUSTOM_FIELD_STATUS,
  BackfillCustomFieldRequest,
  BackfillCustomFieldResponse,
} from './types';
import { buildScopePayload, createScopePayload } from './utils/scopeUtils';
import { MAX_CUSTOM_FIELD_BACKFILL } from '@/constants/custom_fields';
import { TicketCustomField } from '@/app/(dashboard)/tickets/types';
import { getAuthHeaders } from '@/lib/api-headers';

export interface CustomFieldFeedbackResponse {
  success: boolean;
  feedback_id: string;
  updated: boolean;
}

export const addCustomField = async (
  accessToken: string,
  customFieldData: CustomField,
  teamId?: string,
): Promise<{
  success: boolean;
  id?: string;
  partialSuccess?: boolean;
  failedAttachments?: Array<{ index: number; error: string }>;
}> => {
  // Create the definition first with the first attachment
  const firstAttachment = customFieldData.attachments?.[0];
  const firstScopePayload: CustomFieldAttachmentScopePayload | undefined = firstAttachment
    ? createScopePayload(firstAttachment)
    : undefined;

  const body = {
    name: customFieldData.name,
    description: customFieldData.description,
    field_type: customFieldData.field_type,
    ...(customFieldData.premium_system_prompt !== undefined && {
      premium_system_prompt: customFieldData.premium_system_prompt,
    }),
    ...(customFieldData.premium_user_message !== undefined && {
      premium_user_message: customFieldData.premium_user_message,
    }),
    ...(customFieldData.llm_model_config !== undefined && {
      llm_model_config: customFieldData.llm_model_config,
    }),
    ...(customFieldData.used_in_rubrics !== undefined && {
      used_in_rubrics: customFieldData.used_in_rubrics,
    }),
    ...(customFieldData.is_message_level !== undefined && {
      is_message_level: customFieldData.is_message_level,
    }),
    ...(customFieldData.is_computed !== undefined && {
      is_computed: customFieldData.is_computed,
    }),
    ...(customFieldData.field_type === CustomFieldType.STRING && {
      examples: customFieldData.examples,
    }),
    ...(customFieldData.field_type === CustomFieldType.SELECTOR && {
      options: (customFieldData as SelectorCustomField).options,
    }),
    ...(customFieldData.field_type === CustomFieldType.OBJECT && {
      schema: (customFieldData as ObjectCustomField).schema,
    }),
    ...buildScopePayload(teamId, firstScopePayload),
  };

  const response = await fetch(SERVER_ROUTES.CUSTOM_FIELDS.ADD_CUSTOM_FIELD, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to add custom field');
  }

  const result = await response.json();

  // If there are additional attachments beyond the first one, add them
  if (customFieldData.attachments && customFieldData?.attachments?.length > 1 && result.id) {
    const remainingAttachments = customFieldData.attachments.slice(1);
    const failedAttachments: Array<{ index: number; error: string }> = [];

    for (let i = 0; i < remainingAttachments.length; i++) {
      const attachment = remainingAttachments[i];
      try {
        const scopePayload = createScopePayload(attachment);
        // Preserve the attachment's enabled state, defaulting to true only if undefined
        const enabledState = attachment.enabled !== undefined ? attachment.enabled : true;
        await addCustomFieldAttachment(accessToken, result.id, scopePayload, enabledState);
      } catch (error) {
        const errorMessage = error instanceof Error ? error.message : String(error);
        console.error(
          `Failed to add attachment ${i + 2}/${customFieldData.attachments.length}:`,
          errorMessage,
        );
        failedAttachments.push({ index: i + 2, error: errorMessage });
      }
    }

    // If some attachments failed, include that info in the result
    if (failedAttachments.length > 0) {
      console.warn(
        `Custom field created but ${failedAttachments.length} attachment(s) failed to add`,
      );
      return {
        ...result,
        partialSuccess: true,
        failedAttachments,
      };
    }
  }

  return result;
};

export const archiveCustomField = async (
  accessToken: string,
  customFieldId: string,
): Promise<{ success: boolean }> => {
  const body = {
    id: customFieldId,
  };

  const response = await fetch(SERVER_ROUTES.CUSTOM_FIELDS.ARCHIVE_CUSTOM_FIELD, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to archive custom field');
  }

  return await response.json();
};

export const unarchiveCustomField = async (
  accessToken: string,
  customFieldId: string,
): Promise<{ success: boolean }> => {
  const body = {
    id: customFieldId,
  };

  const response = await fetch(SERVER_ROUTES.CUSTOM_FIELDS.UNARCHIVE_CUSTOM_FIELD, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to unarchive custom field');
  }

  return await response.json();
};

interface DeleteCustomFieldArgsIface {
  accessToken: string;
  customFieldData: CustomField;
  teamId?: string;
  deleteDefinition?: boolean;
}

export const deleteCustomField = async (
  args: DeleteCustomFieldArgsIface,
): Promise<{ success: boolean }> => {
  const { accessToken, customFieldData, teamId, deleteDefinition } = {
    deleteDefinition: false,
    ...args,
  };
  const body = {
    id: customFieldData.id,
    ...(deleteDefinition ? { delete_definition: true } : {}),
  };

  const response = await fetch(SERVER_ROUTES.CUSTOM_FIELDS.DELETE_CUSTOM_FIELD, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({
      ...body,
      ...(!deleteDefinition && teamId ? { team_id: teamId } : {}),
    }),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to delete custom field');
  }

  return await response.json();
};

export const updateCustomField = async (
  accessToken: string,
  customFieldData: CustomField,
  teamId?: string,
): Promise<{ success: boolean }> => {
  const body = {
    id: customFieldData.id,
    name: customFieldData.name,
    description: customFieldData.description,
    field_type: customFieldData.field_type,
    ...(customFieldData.premium_system_prompt !== undefined && {
      premium_system_prompt: customFieldData.premium_system_prompt,
    }),
    ...(customFieldData.premium_user_message !== undefined && {
      premium_user_message: customFieldData.premium_user_message,
    }),
    ...(customFieldData.llm_model_config !== undefined && {
      llm_model_config: customFieldData.llm_model_config,
    }),
    ...(customFieldData.used_in_rubrics !== undefined && {
      used_in_rubrics: customFieldData.used_in_rubrics,
    }),
    ...(customFieldData.is_message_level !== undefined && {
      is_message_level: customFieldData.is_message_level,
    }),
    ...(customFieldData.is_computed !== undefined && {
      is_computed: customFieldData.is_computed,
    }),
    ...(customFieldData.field_type === CustomFieldType.STRING && {
      examples: customFieldData.examples,
    }),
    ...(customFieldData.field_type === CustomFieldType.SELECTOR && {
      options: (customFieldData as SelectorCustomField).options,
    }),
    ...(customFieldData.field_type === CustomFieldType.OBJECT && {
      schema: (customFieldData as ObjectCustomField).schema,
    }),
  };

  const response = await fetch(SERVER_ROUTES.CUSTOM_FIELDS.UPDATE_CUSTOM_FIELD, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    // Do NOT include team_id here; attachments are individual and scoped explicitly
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to update custom field');
  }

  return await response.json();
};

interface GetAllCustomFieldsArgsIface {
  accessToken: string;
  teamId?: string;
  status?: CustomFieldStatus;
  options?: { onlyRubrics?: boolean };
}

export const getAllCustomFields = async (
  args: GetAllCustomFieldsArgsIface,
): Promise<CustomField[]> => {
  const { accessToken, teamId, status, options } = {
    status: CUSTOM_FIELD_STATUS.ACTIVE,
    ...args,
  };
  const params = new URLSearchParams();
  if (teamId) params.set('team_id', teamId);
  if (status) params.set('status', status);
  if (options?.onlyRubrics) params.set('only_rubrics', 'true');
  const url = `${SERVER_ROUTES.CUSTOM_FIELDS.GET_ALL_CUSTOM_FIELDS}${params.toString() ? `?${params.toString()}` : ''}`;
  const response = await fetch(url, {
    method: 'GET',
    headers: getAuthHeaders({ accessToken: accessToken }),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to get all custom fields');
  }

  return await response.json();
};

export const addCustomFieldAttachment = async (
  accessToken: string,
  customFieldId: string,
  scopePayload: CustomFieldAttachmentScopePayload,
  enabled: boolean = true,
): Promise<{ success: boolean }> => {
  const body = {
    id: customFieldId,
    enabled,
    ...buildScopePayload(undefined, scopePayload),
  };

  const response = await fetch(SERVER_ROUTES.CUSTOM_FIELDS.UPDATE_CUSTOM_FIELD, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to add attachment');
  }

  return await response.json();
};

export const updateCustomFieldAttachment = async (
  accessToken: string,
  customFieldId: string,
  scopePayload: CustomFieldAttachmentScopePayload,
  enabled: boolean,
): Promise<{ success: boolean }> => {
  const body = {
    id: customFieldId,
    enabled,
    ...buildScopePayload(undefined, scopePayload),
  };

  const response = await fetch(SERVER_ROUTES.CUSTOM_FIELDS.UPDATE_CUSTOM_FIELD, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to update attachment');
  }

  return await response.json();
};

export const deleteCustomFieldAttachment = async (
  accessToken: string,
  customFieldId: string,
  scopePayload: CustomFieldAttachmentScopePayload,
): Promise<{ success: boolean }> => {
  const body = {
    id: customFieldId,
    ...buildScopePayload(undefined, scopePayload),
  };

  const response = await fetch(SERVER_ROUTES.CUSTOM_FIELDS.DELETE_CUSTOM_FIELD, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to delete attachment');
  }

  return await response.json();
};

export const backfillCustomField = async (
  accessToken: string,
  request: BackfillCustomFieldRequest,
  dryRun: boolean = false,
): Promise<BackfillCustomFieldResponse> => {
  const body = {
    custom_field_id: request.custom_field_id,
    ticket_medium: request.ticket_medium,
    limit: request.limit ?? MAX_CUSTOM_FIELD_BACKFILL,
    overwrite: request.overwrite ?? true,
    dry_run: dryRun,
  };

  const response = await fetch(SERVER_ROUTES.CUSTOM_FIELDS.BACKFILL_CUSTOM_FIELD, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to start backfill job');
  }

  return await response.json();
};

export const getFeedbackByTicket = async (
  accessToken: string,
  ticketId: string,
): Promise<
  Array<{
    custom_field_id: string;
    custom_field_name: string;
    is_correct: boolean;
    reason: string;
    created_at: string;
  }>
> => {
  const params = new URLSearchParams({ ticket_id: ticketId });
  const url = `${SERVER_ROUTES.CUSTOM_FIELDS.GET_FEEDBACK_BY_TICKET}?${params.toString()}`;

  const response = await fetch(url, {
    method: 'GET',
    headers: getAuthHeaders({ accessToken: accessToken }),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to get feedback by ticket');
  }

  return await response.json();
};

export const submitCustomFieldFeedback = async (
  accessToken: string,
  customField: TicketCustomField,
  ticketId: string,
  ticketMedium: string,
  isCorrect: boolean,
  reason?: string,
): Promise<CustomFieldFeedbackResponse> => {
  // Send all value fields to the server - let backend determine which to use
  const body = {
    custom_field_name: customField.name,
    ticket_id: ticketId,
    ticket_medium: ticketMedium,
    string_val: customField.string_val,
    number_val: customField.number_val,
    boolean_val: customField.boolean_val,
    json_val: customField.json_val,
    is_correct: isCorrect,
    ...(reason && { reason }),
  };

  const response = await fetch(SERVER_ROUTES.CUSTOM_FIELDS.SUBMIT_FEEDBACK, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.error || 'Failed to submit feedback');
  }

  return await response.json();
};
