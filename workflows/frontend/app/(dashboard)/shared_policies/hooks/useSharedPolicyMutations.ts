import { useCallback } from 'react';
import { useUpdateTemplate, QUERY_KEYS } from '../page.state';
import { bulkUpdateAgentsToLatestVersion } from '../actions';
import { toast } from 'sonner';
import { useQueryClient } from '@tanstack/react-query';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import type { SharedPolicyTemplate, SharedPolicyVersion, AttachedAgent } from '../types';

/**
 * Hook for updating shared policy metadata (name, description)
 * Handles API calls, caching, and user feedback
 */
export const useUpdateSharedPolicyMetadata = () => {
  const updateTemplate = useUpdateTemplate();

  const updateMetadata = useCallback(
    async (templateId: string, field: string, value: string) => {
      try {
        await updateTemplate.mutateAsync({
          templateId,
          payload: { [field]: value },
        });
        toast.success(`${field.charAt(0).toUpperCase() + field.slice(1)} updated`);
      } catch (error) {
        const message = error instanceof Error ? error.message : `Failed to update ${field}`;
        toast.error(message);
        throw error;
      }
    },
    [updateTemplate],
  );

  return { updateMetadata, isPending: updateTemplate.isPending };
};

/**
 * Hook for bulk updating agents to the latest shared policy version
 * Handles API calls, caching, and user feedback
 */
export const useBulkUpdateAgentsToLatestVersion = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const queryClient = useQueryClient();

  const bulkUpdate = useCallback(
    async (templateId: string, attachedAgents: AttachedAgent[], latestVersionId: string) => {
      if (!accessToken) {
        throw new Error('Not authenticated');
      }

      const result = await bulkUpdateAgentsToLatestVersion(
        accessToken,
        templateId,
        attachedAgents.map((a) => ({
          agent_id: a.agent_id,
          pinned_version_id: a.pinned_version_id,
        })),
        latestVersionId,
      );

      // Only show toast and invalidate once at the end
      if (result.updated > 0 || result.errors.length > 0) {
        if (result.updated > 0) {
          toast.success(
            `Updated ${result.updated} agent${result.updated > 1 ? 's' : ''} to latest version`,
          );
        }

        if (result.errors.length > 0) {
          toast.error(
            `Failed to update ${result.errors.length} agent${result.errors.length > 1 ? 's' : ''}`,
          );
        }

        // Invalidate after showing toasts to prevent re-render during toast display
        await queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.TEMPLATES] });
      }

      return result;
    },
    [accessToken, queryClient],
  );

  return { bulkUpdate };
};
