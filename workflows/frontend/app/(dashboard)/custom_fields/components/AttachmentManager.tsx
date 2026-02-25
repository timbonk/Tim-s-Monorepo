'use client';

import React, { useState, useMemo } from 'react';
import { Button } from '@/components/ui/button';
import { Switch } from '@/components/ui/switch';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';
import { Plus, Trash2, AlertCircle, Users, FileText, Play } from 'lucide-react';
import { Body, BodySmall } from '@/components/typography/brand';
import { Badge } from '@/components/ui/badge';
import {
  CustomFieldAttachmentInfo,
  CustomFieldAttachmentScopePayload,
  CustomFieldScope,
} from '../types';
import {
  createScopePayload,
  getAttachmentKey,
  sortAttachmentsByHierarchy,
  getScopeDisplayInfo,
} from '../utils/scopeUtils';
import { createScopeChangeHandler } from '../utils/inputHandlers';
import { useAgents, useAgentVersions } from '../../agents/page.state';
import { useAllTeams } from '../../teams/page.state';
import { useActiveTeamHeader } from '@/hooks/useTeams';

interface AttachmentManagerProps {
  customFieldId?: string;
  attachments: CustomFieldAttachmentInfo[];
  onToggleAttachment: (scopePayload: CustomFieldAttachmentScopePayload, enabled: boolean) => void;
  onAddAttachment: (scopePayload: CustomFieldAttachmentScopePayload) => void;
  onRemoveAttachment: (scopePayload: CustomFieldAttachmentScopePayload) => void;
  disabled?: boolean;
  // Additional control flags to independently disable switches or removal
  switchesDisabled?: boolean;
  removeDisabled?: boolean;
}

interface AddAttachmentDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onAdd: (scopePayload: CustomFieldAttachmentScopePayload) => void;
  existingScopes: Set<string>;
}

const AddAttachmentDialog = ({
  isOpen,
  onClose,
  onAdd,
  existingScopes,
}: AddAttachmentDialogProps) => {
  const [selectedScope, setSelectedScope] = useState<CustomFieldScope>(CustomFieldScope.TEAM);
  const [selectedTemplateId, setSelectedTemplateId] = useState<string>('');
  const [selectedAgentId, setSelectedAgentId] = useState<string>('');
  const [agentTemplateForAgentScope, setAgentTemplateForAgentScope] = useState<string>('');

  // Get current team - team scope always uses the active team
  const activeTeamId = useActiveTeamHeader();

  // Create reusable scope change handler
  const handleScopeChange = createScopeChangeHandler(setSelectedScope, () => {
    setSelectedTemplateId('');
    setSelectedAgentId('');
    setAgentTemplateForAgentScope('');
  });

  const { data: agentsData } = useAgents();
  const { data: teamsData } = useAllTeams();
  const { data: versionsData } = useAgentVersions(agentTemplateForAgentScope || undefined, 1);

  // Get current team name for display
  const currentTeamName = useMemo(() => {
    if (!activeTeamId || !teamsData) return 'Current Team';
    const team = teamsData.find((t: any) => t.id === activeTeamId);
    return team?.name || 'Current Team';
  }, [activeTeamId, teamsData]);

  // Filter templates to only show those belonging to current team
  const teamTemplates = useMemo(() => {
    if (!agentsData?.agent_templates || !activeTeamId) return [];
    return agentsData.agent_templates.filter((t: any) => t.team === activeTeamId);
  }, [agentsData?.agent_templates, activeTeamId]);

  const availableScopes = useMemo(() => {
    const scopes: { value: CustomFieldScope; label: string; disabled: boolean }[] = [];
    scopes.push(
      { value: CustomFieldScope.TEAM, label: 'Team', disabled: false },
      { value: CustomFieldScope.TEMPLATE, label: 'Agent Template', disabled: false },
      { value: CustomFieldScope.AGENT, label: 'Agent Version', disabled: false },
    );
    return scopes;
  }, [existingScopes]);

  const canAdd = useMemo(() => {
    switch (selectedScope) {
      case CustomFieldScope.TEAM:
        // Team scope uses current team - check if it already exists
        return !!activeTeamId && !existingScopes.has(`TEAM:${activeTeamId}`);
      case CustomFieldScope.TEMPLATE:
        return selectedTemplateId !== '' && !existingScopes.has(`TEMPLATE:${selectedTemplateId}`);
      case CustomFieldScope.AGENT:
        return selectedAgentId !== '' && !existingScopes.has(`AGENT:${selectedAgentId}`);
      default:
        return false;
    }
  }, [selectedScope, activeTeamId, selectedTemplateId, selectedAgentId, existingScopes]);

  const handleAdd = () => {
    let scopePayload: CustomFieldAttachmentScopePayload;

    switch (selectedScope) {
      case CustomFieldScope.TEAM:
        if (!activeTeamId) return;
        scopePayload = { scope: CustomFieldScope.TEAM, team_id: activeTeamId };
        break;
      case CustomFieldScope.TEMPLATE:
        scopePayload = {
          scope: CustomFieldScope.TEMPLATE,
          agent_template_id: selectedTemplateId,
        };
        break;
      case CustomFieldScope.AGENT:
        scopePayload = { scope: CustomFieldScope.AGENT, agent_id: selectedAgentId };
        break;
      default:
        return;
    }

    onAdd(scopePayload);
    onClose();

    // Reset form
    setSelectedScope(CustomFieldScope.TEAM);
    setSelectedTemplateId('');
    setSelectedAgentId('');
    setAgentTemplateForAgentScope('');
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Add Attachment Scope</DialogTitle>
        </DialogHeader>
        <div className="space-y-4">
          <div>
            <Body>Scope Type</Body>
            <BodySmall isSecondary={true} className="mb-2">
              Choose where this custom field should be available.
            </BodySmall>
            <Select value={selectedScope} onValueChange={handleScopeChange}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {availableScopes?.map((scope) => (
                  <SelectItem key={scope.value} value={scope.value} disabled={scope.disabled}>
                    {scope.label}
                    {scope.disabled && ' (Already exists)'}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {selectedScope === CustomFieldScope.TEAM && (
            <div>
              <Body>Team</Body>
              <BodySmall isSecondary={true} className="mb-2">
                Custom field will be scoped to your current team.
              </BodySmall>
              <div className="flex items-center gap-2 px-3 py-2 border rounded-md bg-muted/30">
                <Users className="h-4 w-4 text-muted-foreground" />
                <span className="text-sm font-medium">{currentTeamName}</span>
              </div>
              {existingScopes.has(`TEAM:${activeTeamId}`) && (
                <BodySmall className="mt-2 text-amber-500">
                  A team-scoped attachment already exists for this team.
                </BodySmall>
              )}
            </div>
          )}

          {selectedScope === CustomFieldScope.TEMPLATE && (
            <div>
              <Body>Select Agent Template</Body>
              <BodySmall isSecondary={true} className="mb-2">
                Only templates in your current team are shown.
              </BodySmall>
              <Select value={selectedTemplateId} onValueChange={setSelectedTemplateId}>
                <SelectTrigger>
                  <SelectValue placeholder="Choose a template" />
                </SelectTrigger>
                <SelectContent>
                  {teamTemplates.length === 0 ? (
                    <SelectItem value="_none" disabled>
                      No templates in this team
                    </SelectItem>
                  ) : (
                    teamTemplates.map((template: any) => (
                      <SelectItem key={template.id} value={template.id}>
                        {template.name}
                      </SelectItem>
                    ))
                  )}
                </SelectContent>
              </Select>
            </div>
          )}

          {selectedScope === CustomFieldScope.AGENT && (
            <div className="space-y-4">
              <div>
                <Body>Select Agent Template</Body>
                <BodySmall isSecondary={true} className="mb-2">
                  First choose a template to load its versions. Only templates in your current team
                  are shown.
                </BodySmall>
                <Select
                  value={agentTemplateForAgentScope}
                  onValueChange={(value: string) => {
                    setAgentTemplateForAgentScope(value);
                    setSelectedAgentId(''); // Reset agent selection
                  }}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="Select template" />
                  </SelectTrigger>
                  <SelectContent>
                    {teamTemplates.length === 0 ? (
                      <SelectItem value="_none" disabled>
                        No templates in this team
                      </SelectItem>
                    ) : (
                      teamTemplates.map((template: any) => (
                        <SelectItem key={template.id} value={template.id}>
                          {template.name}
                        </SelectItem>
                      ))
                    )}
                  </SelectContent>
                </Select>
              </div>

              <div>
                <Body>Select Agent Version</Body>
                <Select
                  value={selectedAgentId}
                  onValueChange={setSelectedAgentId}
                  disabled={!agentTemplateForAgentScope}
                >
                  <SelectTrigger>
                    <SelectValue
                      placeholder={
                        agentTemplateForAgentScope ? 'Select version' : 'Select template first'
                      }
                    />
                  </SelectTrigger>
                  <SelectContent>
                    {(versionsData?.agents || []).map((version: any) => (
                      <SelectItem key={version.id} value={version.id}>
                        {version.version != null ? `v${version.version}` : 'Draft'} —{' '}
                        {version.name || version.id}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>
          )}
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={handleAdd} disabled={!canAdd}>
            Add Attachment
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export const AttachmentManager = ({
  customFieldId,
  attachments,
  onToggleAttachment,
  onAddAttachment,
  onRemoveAttachment,
  disabled = false,
  switchesDisabled = false,
  removeDisabled = false,
}: AttachmentManagerProps) => {
  const [isAddDialogOpen, setIsAddDialogOpen] = useState(false);

  const existingScopes = useMemo(() => {
    const scopes = new Set<string>();
    attachments.forEach((att) => {
      scopes.add(getAttachmentKey(att));
    });
    return scopes;
  }, [attachments]);

  // Using utility function instead of local implementation

  const getScopeIcon = (scope: CustomFieldScope) => {
    switch (scope) {
      case CustomFieldScope.TEAM:
        return Users;
      case CustomFieldScope.TEMPLATE:
        return FileText;
      case CustomFieldScope.AGENT:
        return Play;
      default:
        return AlertCircle;
    }
  };

  const getScopeColors = (scope: CustomFieldScope, enabled: boolean) => {
    const baseColors = {
      TEAM: {
        bg: 'bg-green-500/10',
        text: 'text-green-400',
        border: 'border-green-500/20',
        hover: 'hover:bg-green-500/20',
      },
      TEMPLATE: {
        bg: 'bg-orange-500/10',
        text: 'text-orange-400',
        border: 'border-orange-500/20',
        hover: 'hover:bg-orange-500/20',
      },
      AGENT: {
        bg: 'bg-cyan-500/10',
        text: 'text-cyan-400',
        border: 'border-cyan-500/20',
        hover: 'hover:bg-cyan-500/20',
      },
    };

    const colors = baseColors[scope] || baseColors.TEAM;

    if (!enabled) {
      return {
        bg: 'bg-muted-foreground/5',
        text: 'text-muted-foreground',
        border: 'border-muted-foreground/10',
        hover: 'hover:bg-muted-foreground/10',
      };
    }

    return colors;
  };

  // Using getScopeDisplayInfo from utilities instead

  return (
    <div className="space-y-4">
      <div>
        <Body>Attachment Scopes</Body>
        <BodySmall isSecondary={true}>
          Manage where this custom field is available and whether it's enabled.
        </BodySmall>
      </div>

      {attachments.length === 0 ? (
        <div className="space-y-2">
          <div className="flex items-center justify-center p-6 border-2 border-dashed border-muted-foreground/25 rounded-lg bg-muted/20">
            <div className="text-center space-y-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-muted-foreground/10 mx-auto">
                <AlertCircle className="h-6 w-6 text-muted-foreground" />
              </div>
              <div>
                <Body className="text-muted-foreground mb-1">No scopes defined</Body>
                <BodySmall isSecondary={true}>
                  Add a scope to make this field available in your team.
                </BodySmall>
              </div>
            </div>
          </div>

          {!disabled && (
            <div className="border-2 border-dashed border-muted-foreground/25 rounded-lg p-4 bg-muted/10 hover:bg-muted/20 transition-colors">
              <Button
                variant="ghost"
                onClick={() => setIsAddDialogOpen(true)}
                className="w-full h-auto py-3 text-muted-foreground hover:text-foreground flex items-center justify-center space-x-2"
              >
                <Plus className="h-4 w-4" />
                <span>Add Scope</span>
              </Button>
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-2">
          {sortAttachmentsByHierarchy(attachments).map((att, idx) => {
            // Normalize enabled state - treat undefined/null as true (active by default)
            const isEnabled = att.enabled ?? true;

            const scopePayload = createScopePayload(att);
            const displayInfo = getScopeDisplayInfo(att);
            const ScopeIcon = getScopeIcon(att.scope);
            const colors = getScopeColors(att.scope, isEnabled);
            // Use a stable key based on scope and identifiers, not index
            const stableKey = att.attachment_id || getAttachmentKey(att);

            return (
              <div
                key={stableKey}
                className={`group relative flex items-center border rounded-lg px-4 py-3 transition-all duration-200 ${
                  isEnabled
                    ? `bg-background ${colors.border} ${colors.hover}`
                    : 'bg-muted/30 border-muted-foreground/20 hover:bg-muted/40'
                }`}
              >
                <div className="flex items-center space-x-3 flex-1 min-w-0">
                  <div
                    className={`flex h-8 w-8 items-center justify-center rounded-md transition-colors ${colors.bg} ${colors.text}`}
                  >
                    <ScopeIcon className="h-4 w-4" />
                  </div>
                  <div className="flex flex-col flex-1 min-w-0">
                    <div className="flex items-center space-x-2">
                      <span
                        className={`text-sm font-medium ${
                          isEnabled ? 'text-foreground' : 'text-muted-foreground'
                        }`}
                      >
                        {displayInfo.label}
                      </span>
                      <Badge
                        variant="outline"
                        className={`text-xs px-1.5 py-0.5 ${
                          isEnabled
                            ? `${colors.bg} ${colors.text} ${colors.border}`
                            : 'bg-muted-foreground/5 text-muted-foreground border-muted-foreground/10'
                        }`}
                      >
                        {isEnabled ? 'Active' : 'Disabled'}
                      </Badge>
                    </div>
                    {displayInfo.sublabel && (
                      <span className="text-xs text-muted-foreground mt-0.5 truncate">
                        {displayInfo.sublabel}
                      </span>
                    )}
                  </div>
                </div>

                <div className="flex items-center space-x-3 flex-shrink-0">
                  <Switch
                    checked={isEnabled}
                    onCheckedChange={(enabled) => onToggleAttachment(scopePayload, enabled)}
                    disabled={disabled || switchesDisabled}
                  />

                  {!disabled && !removeDisabled && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => onRemoveAttachment(scopePayload)}
                      className="h-8 w-8 p-0 opacity-0 group-hover:opacity-100 text-red-400 hover:text-red-300 hover:bg-red-500/10 transition-all duration-200"
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  )}
                </div>
              </div>
            );
          })}

          {!disabled && (
            <div className="border-2 border-dashed border-muted-foreground/25 rounded-lg p-4 bg-muted/10 hover:bg-muted/20 transition-colors">
              <Button
                variant="ghost"
                onClick={() => setIsAddDialogOpen(true)}
                className="w-full h-auto py-3 text-muted-foreground hover:text-foreground flex items-center justify-center space-x-2"
              >
                <Plus className="h-4 w-4" />
                <span>Add Scope</span>
              </Button>
            </div>
          )}
        </div>
      )}

      <AddAttachmentDialog
        isOpen={isAddDialogOpen}
        onClose={() => setIsAddDialogOpen(false)}
        onAdd={onAddAttachment}
        existingScopes={existingScopes}
      />
    </div>
  );
};
