import React, { useState } from 'react';
import { DashboardView, TicketMedium } from '../types';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { Button } from '@/components/ui/button';
import { ChevronDown, Plus, Pencil, Check } from 'lucide-react';
import { Heading4 } from '@/components/typography/brand';
import { cn } from '@/lib/utils';
import AddDashboardViewModal from './modals/AddDashboardViewModal';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { updateDashboardViewName } from '../actions';
import { ViewChartFilter } from '../types';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom, orgConfigsAtom } from '@/jotai/auth';
import { useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import { INTENTS_DRILLDOWN_VIEW_NAME, AGENT_NONE_VALUE } from '../constants';
import { buildChartFiltersFromAgentTemplate } from '../utils';
import { FILTER_FIELD } from '../types';
import { AgentTemplateSelector } from './AgentTemplateSelector';

interface DashboardViewPickerProps {
  value?: string;
  onChange: (value: string) => void;
  options: DashboardView[];
  isLoading?: boolean;
  ticketMedium: TicketMedium;
  className?: string;
}

const DashboardViewPicker: React.FC<DashboardViewPickerProps> = ({
  value,
  onChange,
  options,
  isLoading = false,
  ticketMedium,
  className,
}) => {
  const [showAddDialog, setShowAddDialog] = useState(false);
  const [showEditDialog, setShowEditDialog] = useState(false);
  const [editingViewId, setEditingViewId] = useState<string>('');
  const [editingViewName, setEditingViewName] = useState<string>('');
  const [editingAgentTemplateId, setEditingAgentTemplateId] = useState<string>(AGENT_NONE_VALUE);
  const [originalViewName, setOriginalViewName] = useState<string>('');
  const [originalAgentTemplateId, setOriginalAgentTemplateId] = useState<string>(AGENT_NONE_VALUE);
  const [isOpen, setIsOpen] = useState(false);

  const accessToken = useAtomValue(activeOrgTokenAtom);
  const orgConfigs = useAtomValue(orgConfigsAtom);
  const queryClient = useQueryClient();
  const activeTeamId = useActiveTeamHeader();

  const currentView = React.useMemo(() => {
    return value ? options.find((view) => view.id === value) : undefined;
  }, [options, value]);

  // Get available agents filtered by current ticket medium (including MULTI_MODAL)
  const availableAgents = React.useMemo(() => {
    return (orgConfigs?.agent_versions || []).filter(
      (agent) =>
        agent.agent_type === ticketMedium?.toLowerCase() || agent.agent_type === 'multi_modal',
    );
  }, [orgConfigs?.agent_versions, ticketMedium]);

  const handleEditClick = (e: React.MouseEvent, viewId: string, currentName: string) => {
    e.preventDefault();
    e.stopPropagation();

    // Prevent editing the reserved Intents Drill Down view
    if (currentName === INTENTS_DRILLDOWN_VIEW_NAME) {
      return;
    }

    // Find the view and extract agent template scope if it exists
    const view = options.find((v) => v.id === viewId);
    const currentAgentTemplateId =
      view?.chart_filters?.find((f) => f.field === FILTER_FIELD.AGENT_TEMPLATE)?.values?.[0] ||
      AGENT_NONE_VALUE;

    setEditingViewId(viewId);
    setEditingViewName(currentName);
    setEditingAgentTemplateId(currentAgentTemplateId);
    setOriginalViewName(currentName);
    setOriginalAgentTemplateId(currentAgentTemplateId);
    setShowEditDialog(true);
    setIsOpen(false);
  };

  const handleSaveEdit = async () => {
    if (!accessToken) {
      toast.error('Authentication error');
      return;
    }

    const trimmedName = editingViewName.trim();

    try {
      // Guard again at save time for safety
      if (originalViewName === INTENTS_DRILLDOWN_VIEW_NAME) {
        toast.error('This view name cannot be edited');
        setShowEditDialog(false);
        return;
      }
      // Build chart_filters array if agent template is selected
      const chartFilters: ViewChartFilter[] =
        buildChartFiltersFromAgentTemplate(editingAgentTemplateId) || [];

      await updateDashboardViewName({
        accessToken: accessToken,
        viewId: editingViewId,
        name: trimmedName,
        teamId: activeTeamId,
        chartFilters: chartFilters,
      });

      // Invalidate the account configs query to trigger a refetch
      // This ensures the dropdown gets updated with the new view name and filters
      queryClient.invalidateQueries({
        queryKey: ['account.configs'],
        exact: false,
      });

      setShowEditDialog(false);
      toast.success('View updated successfully');
    } catch (error: unknown) {
      const errorMessage = error instanceof Error ? error.message : 'Failed to update view';
      toast.error(errorMessage);
    }
  };

  const handleCancelEdit = () => {
    setShowEditDialog(false);
    setEditingViewId('');
    setEditingViewName('');
    setEditingAgentTemplateId(AGENT_NONE_VALUE);
    setOriginalViewName('');
    setOriginalAgentTemplateId(AGENT_NONE_VALUE);
  };

  const handleAddView = () => {
    setIsOpen(false);
    setShowAddDialog(true);
  };

  return (
    <>
      <DropdownMenu open={isOpen} onOpenChange={setIsOpen}>
        <DropdownMenuTrigger asChild>
          <Button
            variant="ghost"
            className={cn(
              'h-auto p-0 hover:bg-transparent focus-visible:ring-0 focus-visible:ring-offset-0',
              className,
            )}
          >
            <div className="flex items-center gap-2">
              <Heading4 className="text-primary">{currentView?.name || 'Dashboard'}</Heading4>
              <ChevronDown
                className={cn(
                  'h-4 w-4 text-secondary transition-transform',
                  isOpen && 'transform rotate-180',
                )}
              />
            </div>
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start" className="w-[250px] max-h-[400px] overflow-y-auto">
          {options.map((view) => (
            <DropdownMenuItem
              key={view.id}
              className="flex items-center justify-between group"
              onSelect={() => {
                if (view.id !== value) {
                  onChange(view.id);
                }
              }}
            >
              <div className="flex items-center gap-2 flex-1">
                <span className="flex-1">{view.name}</span>
                {view.id === value && <Check className="h-4 w-4 text-primary" />}
              </div>
              {view.name !== INTENTS_DRILLDOWN_VIEW_NAME && (
                <Button
                  variant="ghost"
                  size="sm"
                  className="h-6 w-6 p-0 opacity-0 group-hover:opacity-100 transition-opacity"
                  onClick={(e) => handleEditClick(e, view.id, view.name)}
                >
                  <Pencil className="h-3 w-3" />
                </Button>
              )}
            </DropdownMenuItem>
          ))}
          <DropdownMenuSeparator />
          <DropdownMenuItem className="flex items-center gap-2" onSelect={handleAddView}>
            <Plus className="h-4 w-4" />
            <span>Add Dashboard View</span>
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      {/* Edit Dialog */}
      <Dialog open={showEditDialog} onOpenChange={setShowEditDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Edit Dashboard View</DialogTitle>
            <DialogDescription>
              Update the name and agent scope for this dashboard view.
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-4 py-4">
            <div className="grid gap-2">
              <Label htmlFor="edit-name">View Name</Label>
              <Input
                id="edit-name"
                value={editingViewName}
                onChange={(e) => setEditingViewName(e.target.value)}
                placeholder="View name"
                autoFocus
              />
            </div>
            <AgentTemplateSelector
              value={editingAgentTemplateId}
              onValueChange={setEditingAgentTemplateId}
              availableAgents={availableAgents}
              id="edit-agent"
            />
          </div>
          <div className="flex justify-end space-x-2">
            <Button variant="outline" onClick={handleCancelEdit}>
              Cancel
            </Button>
            <Button
              onClick={handleSaveEdit}
              disabled={
                editingViewName.trim() === '' ||
                (editingViewName.trim() === originalViewName &&
                  editingAgentTemplateId === originalAgentTemplateId)
              }
            >
              Save
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {/* Add Dashboard View Modal */}
      <AddDashboardViewModal
        open={showAddDialog}
        onOpenChange={setShowAddDialog}
        ticketMedium={ticketMedium}
        onViewCreated={onChange}
      />
    </>
  );
};

export default DashboardViewPicker;
