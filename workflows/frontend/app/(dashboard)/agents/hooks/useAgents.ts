import { activeOrgTokenAtom } from '@/jotai/auth';
import { deleteAgent, getAllAgentTemplates } from '../actions';
import { AgentTemplate, AgentType } from '../types';
import { useAuthInfo } from '@propelauth/react';
import { useAtomValue } from 'jotai';
import { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';

interface AgentFilter {
  agent_type?: AgentType;
}

export const useAgents = (
  filter?: AgentFilter,
): {
  agentsTemplates: AgentTemplate[];
  isLoading: boolean;
  deleteAgent: (agentTemplate: AgentTemplate) => void;
} => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const { loading: authLoading } = useAuthInfo();
  const [isLoading, setIsLoading] = useState(true);
  const [allAgentsTemplates, setAllAgentsTemplates] = useState<AgentTemplate[]>([]);

  // Extract agent_type to use in dependency array
  const agentType = filter?.agent_type;

  // Fetch all agents on page load
  useEffect(() => {
    if (authLoading) {
      return;
    }

    if (!accessToken) {
      setIsLoading(false);
      toast.error('Authentication required. Please log in.');
      return;
    }

    async function fetchAgents(token: string) {
      try {
        const agentsV2 = await getAllAgentTemplates(token);
        setAllAgentsTemplates(agentsV2.agent_templates);
      } catch (error) {
        if (error instanceof Error && error.message.includes('401')) {
          toast.error('Authentication failed. Please try logging out and back in.');
        } else {
          toast.error(
            error instanceof Error
              ? error.message
              : 'Failed to load agents. Please try again later.',
          );
        }
      } finally {
        setIsLoading(false);
      }
    }

    // We know accessToken is not null here
    fetchAgents(accessToken);
  }, [accessToken, authLoading, agentType]);

  const handleDeleteAgent = useCallback(
    (agentTemplate: AgentTemplate) => {
      async function deleteAgentInternal() {
        if (!accessToken) return;
        await deleteAgent(accessToken, agentTemplate.id);
        setAllAgentsTemplates(allAgentsTemplates.filter((a) => a.id !== agentTemplate.id));

        toast.success('Agent successfully deleted');
      }
      deleteAgentInternal();
    },
    [accessToken, allAgentsTemplates],
  );
  return {
    isLoading,
    agentsTemplates: allAgentsTemplates,
    deleteAgent: handleDeleteAgent,
  };
};
