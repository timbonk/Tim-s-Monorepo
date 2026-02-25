import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import {
  CustomField,
  isCustomFieldArchived,
  CustomFieldAttachmentScopePayload,
  CustomFieldStatus,
  CUSTOM_FIELD_STATUS,
  BackfillCustomFieldRequest,
  BackfillCustomFieldResponse,
} from './types';
import {
  addCustomField,
  deleteCustomField,
  getAllCustomFields,
  updateCustomField,
  archiveCustomField,
  unarchiveCustomField,
  addCustomFieldAttachment,
  updateCustomFieldAttachment,
  deleteCustomFieldAttachment,
  backfillCustomField,
} from './actions';
import { toast } from 'sonner';
import { useDebounceAccessToken } from '@/hooks/auth/debounceAccessToken';
import { useActiveTeamHeader } from '@/hooks/useTeams';

// Query keys for caching
const QUERY_KEYS = {
  CUSTOM_FIELDS: 'custom_fields',
} as const;

// Add custom field with optimistic updates
export const useAddCustomField = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (customFieldData: CustomField) => {
      if (!accessToken) throw new Error('No access token');
      return addCustomField(accessToken, customFieldData, activeTeamId);
    },
    onMutate: async (newCustomFieldData: CustomField) => {
      // Cancel any outgoing refetches
      await queryClient.cancelQueries({
        queryKey: [QUERY_KEYS.CUSTOM_FIELDS, accessToken, activeTeamId],
      });

      // Snapshot the previous custom fields value
      const previousCustomFields =
        queryClient.getQueryData<CustomField[]>([
          QUERY_KEYS.CUSTOM_FIELDS,
          accessToken,
          activeTeamId,
        ]) || [];

      // Return the snapshot so we can restore it in case of error
      return { previousCustomFields };
    },
    onError: (err: Error, newCustomFieldData: CustomField, context) => {
      // If the mutation fails, use the context returned from onMutate to rollback
      if (context?.previousCustomFields) {
        queryClient.setQueryData<CustomField[]>(
          [QUERY_KEYS.CUSTOM_FIELDS, accessToken, activeTeamId],
          context.previousCustomFields,
        );
      }
      toast.error(`Failed to add custom field: ${err.message}`);
    },
    onSuccess: (data: { success: boolean; id?: string }, customFieldData: CustomField) => {
      toast.success(`Custom field "${customFieldData.name}" added successfully`);

      // Explicitly invalidate queries to refetch latest data with server-assigned IDs
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.CUSTOM_FIELDS],
        exact: false,
      });
    },
  });
};

// Delete custom field with optimistic updates
export const useDeleteCustomField = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (customFieldData: CustomField) => {
      if (!accessToken) throw new Error('No access token');
      if (!customFieldData.id) throw new Error('Custom field ID is required');
      const isArchived = isCustomFieldArchived(customFieldData);
      // If archived, delete the DEFINITION (no team_id). Otherwise, delete the team attachment (send team_id)
      return deleteCustomField({
        accessToken: accessToken,
        customFieldData: customFieldData,
        teamId: isArchived ? undefined : activeTeamId,
        deleteDefinition: isArchived,
      });
    },
    onMutate: async (customFieldToDelete: CustomField) => {
      // Cancel any outgoing refetches
      await queryClient.cancelQueries({
        queryKey: [QUERY_KEYS.CUSTOM_FIELDS],
        exact: false,
      });

      // Snapshot the previous custom fields value using complete cache keys
      const previousActiveCustomFields =
        queryClient.getQueryData<CustomField[]>([
          QUERY_KEYS.CUSTOM_FIELDS,
          accessToken,
          activeTeamId,
          CUSTOM_FIELD_STATUS.ACTIVE,
        ]) || [];
      const previousArchivedCustomFields =
        queryClient.getQueryData<CustomField[]>([
          QUERY_KEYS.CUSTOM_FIELDS,
          accessToken,
          activeTeamId,
          CUSTOM_FIELD_STATUS.ARCHIVED,
        ]) || [];

      // Optimistically update by removing the custom field from both caches
      const filteredActiveCustomFields = previousActiveCustomFields.filter(
        (customField: CustomField) => customField.id !== customFieldToDelete.id,
      );
      const filteredArchivedCustomFields = previousArchivedCustomFields.filter(
        (customField: CustomField) => customField.id !== customFieldToDelete.id,
      );

      // Update both caches with our optimistic result
      queryClient.setQueryData<CustomField[]>(
        [QUERY_KEYS.CUSTOM_FIELDS, accessToken, activeTeamId, CUSTOM_FIELD_STATUS.ACTIVE],
        filteredActiveCustomFields,
      );
      queryClient.setQueryData<CustomField[]>(
        [QUERY_KEYS.CUSTOM_FIELDS, accessToken, activeTeamId, CUSTOM_FIELD_STATUS.ARCHIVED],
        filteredArchivedCustomFields,
      );

      // Return the snapshots so we can rollback in case of error
      return { previousActiveCustomFields, previousArchivedCustomFields };
    },
    onError: (err: Error, customFieldToDelete: CustomField, context) => {
      // If the mutation fails, use the context returned from onMutate to rollback
      if (context?.previousActiveCustomFields) {
        queryClient.setQueryData<CustomField[]>(
          [QUERY_KEYS.CUSTOM_FIELDS, accessToken, activeTeamId, CUSTOM_FIELD_STATUS.ACTIVE],
          context.previousActiveCustomFields,
        );
      }
      if (context?.previousArchivedCustomFields) {
        queryClient.setQueryData<CustomField[]>(
          [QUERY_KEYS.CUSTOM_FIELDS, accessToken, activeTeamId, CUSTOM_FIELD_STATUS.ARCHIVED],
          context.previousArchivedCustomFields,
        );
      }
      toast.error(`Failed to delete custom field: ${err.message}`);
    },
    onSuccess: (data: { success: boolean }, customFieldData: CustomField) => {
      toast.success(`Custom field "${customFieldData.name}" deleted successfully`);

      // Explicitly invalidate queries to ensure data is in sync with server
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.CUSTOM_FIELDS],
        exact: false,
      });
    },
  });
};

// Update custom field with optimistic updates
export const useUpdateCustomField = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (customFieldData: CustomField) => {
      if (!accessToken) throw new Error('No access token');
      return updateCustomField(accessToken, customFieldData, activeTeamId);
    },
    onMutate: async (customFieldData: CustomField) => {
      // Cancel any outgoing refetches for both active and archived
      await queryClient.cancelQueries({
        queryKey: [QUERY_KEYS.CUSTOM_FIELDS],
        exact: false,
      });

      // Snapshot the previous custom fields values for both statuses
      const previousActiveCustomFields =
        queryClient.getQueryData<CustomField[]>([
          QUERY_KEYS.CUSTOM_FIELDS,
          accessToken,
          activeTeamId,
          CUSTOM_FIELD_STATUS.ACTIVE,
        ]) || [];
      const previousArchivedCustomFields =
        queryClient.getQueryData<CustomField[]>([
          QUERY_KEYS.CUSTOM_FIELDS,
          accessToken,
          activeTeamId,
          CUSTOM_FIELD_STATUS.ARCHIVED,
        ]) || [];

      // Optimistically update the custom field in the appropriate cache
      const isArchived = isCustomFieldArchived(customFieldData);
      const targetCache = isArchived ? previousArchivedCustomFields : previousActiveCustomFields;
      const updatedCache = targetCache.map((customField: CustomField) =>
        customField.id === customFieldData.id
          ? { ...customField, ...customFieldData }
          : customField,
      );

      // Update the appropriate cache with our optimistic result
      if (isArchived) {
        queryClient.setQueryData<CustomField[]>(
          [QUERY_KEYS.CUSTOM_FIELDS, accessToken, activeTeamId, CUSTOM_FIELD_STATUS.ARCHIVED],
          updatedCache,
        );
      } else {
        queryClient.setQueryData<CustomField[]>(
          [QUERY_KEYS.CUSTOM_FIELDS, accessToken, activeTeamId, CUSTOM_FIELD_STATUS.ACTIVE],
          updatedCache,
        );
      }

      // Return the snapshots so we can rollback in case of error
      return { previousActiveCustomFields, previousArchivedCustomFields };
    },
    onError: (err: Error, customFieldData: CustomField, context) => {
      // If the mutation fails, use the context returned from onMutate to rollback
      if (context?.previousActiveCustomFields) {
        queryClient.setQueryData<CustomField[]>(
          [QUERY_KEYS.CUSTOM_FIELDS, accessToken, activeTeamId, CUSTOM_FIELD_STATUS.ACTIVE],
          context.previousActiveCustomFields,
        );
      }
      if (context?.previousArchivedCustomFields) {
        queryClient.setQueryData<CustomField[]>(
          [QUERY_KEYS.CUSTOM_FIELDS, accessToken, activeTeamId, CUSTOM_FIELD_STATUS.ARCHIVED],
          context.previousArchivedCustomFields,
        );
      }
      toast.error(`Failed to update custom field: ${err.message}`);
    },
    onSuccess: (data: { success: boolean }, customFieldData: CustomField) => {
      toast.success(`Custom field updated successfully`);

      // Explicitly invalidate queries to ensure data is in sync with server
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.CUSTOM_FIELDS],
        exact: false,
      });
    },
  });
};

// Get all custom fields
export const useGetAllCustomFields = (status: CustomFieldStatus = CUSTOM_FIELD_STATUS.ACTIVE) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const activeTeamId = useActiveTeamHeader();

  return useQuery({
    queryKey: [QUERY_KEYS.CUSTOM_FIELDS, debouncedToken, activeTeamId, status],
    queryFn: async () => {
      if (!debouncedToken) throw new Error('No access token available');
      return getAllCustomFields({
        accessToken: debouncedToken as string,
        teamId: activeTeamId,
        status: status,
      });
    },
    enabled: !!debouncedToken,
    placeholderData: (previousData) => previousData, // Keep previous data while refetching to prevent flashing
  });
};

// Get only rubric-participating custom fields, filtered to those enabled in current scope
export const useGetRubricFields = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const activeTeamId = useActiveTeamHeader();

  return useQuery<CustomField[]>({
    queryKey: [
      QUERY_KEYS.CUSTOM_FIELDS,
      debouncedToken,
      activeTeamId,
      CUSTOM_FIELD_STATUS.ACTIVE,
      'only_rubrics',
    ],
    queryFn: async () => {
      if (!debouncedToken) throw new Error('No access token available');
      const defs = await getAllCustomFields({
        accessToken: debouncedToken as string,
        teamId: activeTeamId,
        status: CUSTOM_FIELD_STATUS.ACTIVE,
        options: { onlyRubrics: true },
      });
      // Only show fields with at least one enabled attachment visible in this scope
      return (defs || []).filter((cf) => (cf.attachments || []).some((att) => att.enabled));
    },
    enabled: !!debouncedToken,
    placeholderData: (prev) => prev,
  });
};

// Archive custom field
export const useArchiveCustomField = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (customFieldId: string) => {
      if (!accessToken) throw new Error('No access token');
      return archiveCustomField(accessToken, customFieldId);
    },
    onMutate: async (customFieldId: string) => {
      // Cancel any outgoing refetches
      await queryClient.cancelQueries({
        queryKey: [QUERY_KEYS.CUSTOM_FIELDS],
        exact: false,
      });

      // Snapshot the previous custom fields value using complete cache keys
      const previousActiveCustomFields =
        queryClient.getQueryData<CustomField[]>([
          QUERY_KEYS.CUSTOM_FIELDS,
          accessToken,
          activeTeamId,
          CUSTOM_FIELD_STATUS.ACTIVE,
        ]) || [];
      const previousArchivedCustomFields =
        queryClient.getQueryData<CustomField[]>([
          QUERY_KEYS.CUSTOM_FIELDS,
          accessToken,
          activeTeamId,
          CUSTOM_FIELD_STATUS.ARCHIVED,
        ]) || [];

      // Return the snapshots so we can restore them in case of error
      return { previousActiveCustomFields, previousArchivedCustomFields };
    },
    onError: (err: Error, customFieldId: string, context) => {
      // If the mutation fails, use the context returned from onMutate to rollback
      if (context?.previousActiveCustomFields) {
        queryClient.setQueryData<CustomField[]>(
          [QUERY_KEYS.CUSTOM_FIELDS, accessToken, activeTeamId, CUSTOM_FIELD_STATUS.ACTIVE],
          context.previousActiveCustomFields,
        );
      }
      if (context?.previousArchivedCustomFields) {
        queryClient.setQueryData<CustomField[]>(
          [QUERY_KEYS.CUSTOM_FIELDS, accessToken, activeTeamId, CUSTOM_FIELD_STATUS.ARCHIVED],
          context.previousArchivedCustomFields,
        );
      }
      toast.error(`Failed to archive custom field: ${err.message}`);
    },
    onSuccess: (data: { success: boolean }, customFieldId: string) => {
      toast.success('Custom field archived successfully');

      // Invalidate queries to refetch latest data
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.CUSTOM_FIELDS],
        exact: false,
      });
    },
  });
};

// Unarchive custom field
export const useUnarchiveCustomField = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (customFieldId: string) => {
      if (!accessToken) throw new Error('No access token');
      return unarchiveCustomField(accessToken, customFieldId);
    },
    onMutate: async (customFieldId: string) => {
      // Cancel any outgoing refetches
      await queryClient.cancelQueries({
        queryKey: [QUERY_KEYS.CUSTOM_FIELDS],
        exact: false,
      });

      // Snapshot the previous custom fields value using complete cache keys
      const previousActiveCustomFields =
        queryClient.getQueryData<CustomField[]>([
          QUERY_KEYS.CUSTOM_FIELDS,
          accessToken,
          activeTeamId,
          CUSTOM_FIELD_STATUS.ACTIVE,
        ]) || [];
      const previousArchivedCustomFields =
        queryClient.getQueryData<CustomField[]>([
          QUERY_KEYS.CUSTOM_FIELDS,
          accessToken,
          activeTeamId,
          CUSTOM_FIELD_STATUS.ARCHIVED,
        ]) || [];

      // Return the snapshots so we can restore them in case of error
      return { previousActiveCustomFields, previousArchivedCustomFields };
    },
    onError: (err: Error, customFieldId: string, context) => {
      // If the mutation fails, use the context returned from onMutate to rollback
      if (context?.previousActiveCustomFields) {
        queryClient.setQueryData<CustomField[]>(
          [QUERY_KEYS.CUSTOM_FIELDS, accessToken, activeTeamId, CUSTOM_FIELD_STATUS.ACTIVE],
          context.previousActiveCustomFields,
        );
      }
      if (context?.previousArchivedCustomFields) {
        queryClient.setQueryData<CustomField[]>(
          [QUERY_KEYS.CUSTOM_FIELDS, accessToken, activeTeamId, CUSTOM_FIELD_STATUS.ARCHIVED],
          context.previousArchivedCustomFields,
        );
      }
      toast.error(`Failed to unarchive custom field: ${err.message}`);
    },
    onSuccess: (data: { success: boolean }, customFieldId: string) => {
      toast.success('Custom field unarchived successfully');

      // Invalidate queries to refetch latest data
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.CUSTOM_FIELDS],
        exact: false,
      });
    },
  });
};

// Add custom field attachment
export const useAddCustomFieldAttachment = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);

  type AddAttachmentVariables = {
    customFieldId: string;
    scopePayload: CustomFieldAttachmentScopePayload;
    enabled?: boolean;
    silent?: boolean;
  };

  return useMutation<{ success: boolean }, Error, AddAttachmentVariables>({
    mutationFn: async ({ customFieldId, scopePayload, enabled = true }: AddAttachmentVariables) => {
      if (!accessToken) throw new Error('No access token');
      return addCustomFieldAttachment(accessToken, customFieldId, scopePayload, enabled);
    },
    onError: (err: Error, variables: AddAttachmentVariables) => {
      if (!variables?.silent) {
        toast.error(`Failed to add attachment: ${err.message}`);
      }
    },
    onSuccess: (_data: { success: boolean }, variables: AddAttachmentVariables) => {
      if (!variables?.silent) {
        toast.success('Attachment added successfully');
      }
      // Invalidate queries to refetch latest data
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.CUSTOM_FIELDS],
        exact: false,
      });
    },
  });
};

// Update custom field attachment
export const useUpdateCustomFieldAttachment = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);

  type UpdateAttachmentVariables = {
    customFieldId: string;
    scopePayload: CustomFieldAttachmentScopePayload;
    enabled: boolean;
    silent?: boolean;
  };

  return useMutation<{ success: boolean }, Error, UpdateAttachmentVariables>({
    mutationFn: async ({ customFieldId, scopePayload, enabled }: UpdateAttachmentVariables) => {
      if (!accessToken) throw new Error('No access token');
      return updateCustomFieldAttachment(accessToken, customFieldId, scopePayload, enabled);
    },
    onError: (err: Error, variables: UpdateAttachmentVariables) => {
      if (!variables?.silent) {
        toast.error(`Failed to update attachment: ${err.message}`);
      }
    },
    onSuccess: (_data: { success: boolean }, variables: UpdateAttachmentVariables) => {
      if (!variables?.silent) {
        toast.success('Attachment updated successfully');
      }
      // Invalidate queries to refetch latest data
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.CUSTOM_FIELDS],
        exact: false,
      });
    },
  });
};

// Delete custom field attachment
export const useDeleteCustomFieldAttachment = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);

  type DeleteAttachmentVariables = {
    customFieldId: string;
    scopePayload: CustomFieldAttachmentScopePayload;
    silent?: boolean;
  };

  return useMutation<{ success: boolean }, Error, DeleteAttachmentVariables>({
    mutationFn: async ({ customFieldId, scopePayload }: DeleteAttachmentVariables) => {
      if (!accessToken) throw new Error('No access token');
      return deleteCustomFieldAttachment(accessToken, customFieldId, scopePayload);
    },
    onError: (err: Error, variables: DeleteAttachmentVariables) => {
      if (!variables?.silent) {
        toast.error(`Failed to remove attachment: ${err.message}`);
      }
    },
    onSuccess: (_data: { success: boolean }, variables: DeleteAttachmentVariables) => {
      if (!variables?.silent) {
        toast.success('Attachment removed successfully');
      }
      // Invalidate queries to refetch latest data
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.CUSTOM_FIELDS],
        exact: false,
      });
    },
  });
};

// Backfill custom field
export const useBackfillCustomField = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  type BackfillVariables = BackfillCustomFieldRequest & { dryRun?: boolean };

  return useMutation<BackfillCustomFieldResponse, Error, BackfillVariables>({
    mutationFn: async ({ dryRun = false, ...request }: BackfillVariables) => {
      if (!accessToken) throw new Error('No access token');
      return backfillCustomField(accessToken, request, dryRun);
    },
    onError: (err: Error) => {
      toast.error(`Failed to start backfill: ${err.message}`);
    },
    onSuccess: (data: BackfillCustomFieldResponse, variables: BackfillVariables) => {
      if (variables.dryRun) {
        const stats = data.stats;
        toast.success(
          `Preview completed: ${stats?.successful || 0} successful, ${stats?.failed || 0} failed out of ${stats?.sampled || 0} sampled`,
        );
      } else {
        toast.success(`Backfill job started! ${data.accepted ?? 0} tickets queued`);
      }
    },
  });
};
