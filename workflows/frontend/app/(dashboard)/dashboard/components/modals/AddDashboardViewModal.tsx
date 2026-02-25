import React, { useState } from 'react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom, orgConfigsAtom } from '@/jotai/auth';
import { useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { createDashboardView } from '../../actions';
import { TicketMedium } from '../../types';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import { AGENT_NONE_VALUE } from '../../constants';
import { buildChartFiltersFromAgentTemplate } from '../../utils';
import { AgentTemplateSelector } from '../AgentTemplateSelector';

interface AddDashboardViewModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  ticketMedium: TicketMedium;
  onViewCreated: (viewId: string) => void;
}

const AddDashboardViewModal: React.FC<AddDashboardViewModalProps> = ({
  open,
  onOpenChange,
  ticketMedium,
  onViewCreated,
}) => {
  const [name, setName] = useState('');
  const [selectedAgentTemplateId, setSelectedAgentTemplateId] = useState<string>(AGENT_NONE_VALUE);
  const [isCreating, setIsCreating] = useState(false);

  const accessToken = useAtomValue(activeOrgTokenAtom);
  const orgConfigs = useAtomValue(orgConfigsAtom);
  const queryClient = useQueryClient();
  const activeTeamId = useActiveTeamHeader();

  // Get available agents filtered by current ticket medium (including MULTI_MODAL)
  const availableAgents = React.useMemo(() => {
    return (orgConfigs?.agent_versions || []).filter(
      (agent) =>
        agent.agent_type === ticketMedium?.toLowerCase() || agent.agent_type === 'multi_modal',
    );
  }, [orgConfigs?.agent_versions, ticketMedium]);

  const handleCreate = async () => {
    if (!accessToken) {
      toast.error('Authentication error');
      return;
    }

    const trimmedName = name.trim();
    if (!trimmedName) {
      toast.error('Please enter a view name');
      return;
    }

    setIsCreating(true);

    try {
      // Build chart_filters array if agent template is selected
      const chartFilters = buildChartFiltersFromAgentTemplate(selectedAgentTemplateId);

      const response = await createDashboardView({
        accessToken: accessToken,
        name: trimmedName,
        ticketMedium: ticketMedium,
        chartFilters: chartFilters,
        teamId: activeTeamId,
      });

      // Invalidate the account configs query to trigger a refetch
      // This ensures the dropdown gets updated with the new view
      await queryClient.invalidateQueries({
        queryKey: ['account.configs'],
        exact: false,
      });

      toast.success('Dashboard view created successfully');
      onViewCreated(response.id);
      onOpenChange(false);

      // Reset form
      setName('');
      setSelectedAgentTemplateId(AGENT_NONE_VALUE);
    } catch (error: unknown) {
      const errorMessage =
        error instanceof Error ? error.message : 'Failed to create dashboard view';
      toast.error(errorMessage);
    } finally {
      setIsCreating(false);
    }
  };

  const handleCancel = () => {
    setName('');
    setSelectedAgentTemplateId(AGENT_NONE_VALUE);
    onOpenChange(false);
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[425px]">
        <DialogHeader>
          <DialogTitle>Create Dashboard View</DialogTitle>
          <DialogDescription>
            Create a new dashboard view for {ticketMedium === TicketMedium.VOICE ? 'voice' : 'chat'}{' '}
            analytics. You can optionally scope it to a specific agent.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-4 py-4">
          <div className="grid gap-2">
            <Label htmlFor="name">View Name</Label>
            <Input
              id="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., Support Team Dashboard"
              autoFocus
            />
          </div>
          <AgentTemplateSelector
            value={selectedAgentTemplateId}
            onValueChange={setSelectedAgentTemplateId}
            availableAgents={availableAgents}
          />
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={handleCancel} disabled={isCreating}>
            Cancel
          </Button>
          <Button onClick={handleCreate} disabled={isCreating || !name.trim()}>
            {isCreating ? 'Creating...' : 'Create View'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default AddDashboardViewModal;
