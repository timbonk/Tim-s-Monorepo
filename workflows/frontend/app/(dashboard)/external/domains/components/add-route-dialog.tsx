'use client';

import { useState, useEffect, useRef } from 'react';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { ScrollArea } from '@/components/ui/scroll-area';
import { BodySmall } from '@/components/typography/brand';
import type { Domain, EmailRoute } from '@/app/(dashboard)/external/domains/types';
import type { AgentTemplate, AgentVersionResponse } from '@/app/(dashboard)/agents/types';
import { useMultiModalAgents, useAgentVersions, useCreateEmailRoute } from '../page.state';

type VersionSelectionMode = 'live' | 'version';

interface AddRouteDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  domain: Domain;
  existingRoute?: EmailRoute | null;
}

export const AddRouteDialog = ({
  open,
  onOpenChange,
  domain,
  existingRoute,
}: AddRouteDialogProps) => {
  const isEditing = Boolean(existingRoute);
  const teamScoped = Boolean(domain.team_id);

  // Form state
  const [emailLocalPart, setEmailLocalPart] = useState('');
  const [selectedAgentId, setSelectedAgentId] = useState<string>('');
  const [versionMode, setVersionMode] = useState<VersionSelectionMode>('live');
  const [selectedVersionId, setSelectedVersionId] = useState<string>('');
  const [fromName, setFromName] = useState('');

  // Track initialization to prevent race condition between useEffects
  const isInitializingRef = useRef(false);

  // Hooks
  const { data: multiModalAgents, isLoading: agentsLoading } = useMultiModalAgents();
  const { data: versionsData, isLoading: versionsLoading } = useAgentVersions(selectedAgentId);
  const createMutation = useCreateEmailRoute(teamScoped);

  const versions = versionsData?.agents || [];

  // Pre-populate form when editing
  useEffect(() => {
    if (existingRoute && open) {
      // Mark as initializing to prevent the version reset effect from interfering
      isInitializingRef.current = true;

      // Extract local part from email
      const localPart = existingRoute.email.split('@')[0] || '';
      setEmailLocalPart(localPart);
      setSelectedAgentId(existingRoute.agent_template_id);
      setFromName(existingRoute.from_name || '');

      // Set version mode based on whether there's a pinned agent
      if (existingRoute.agent_id) {
        setVersionMode('version');
        setSelectedVersionId(existingRoute.agent_id);
      } else {
        setVersionMode('live');
        setSelectedVersionId('');
      }

      // Clear initialization flag after React commits state updates
      setTimeout(() => {
        isInitializingRef.current = false;
      }, 0);
    }
  }, [existingRoute, open]);

  // Reset form when dialog closes
  useEffect(() => {
    if (!open) {
      setEmailLocalPart('');
      setSelectedAgentId('');
      setVersionMode('live');
      setSelectedVersionId('');
      setFromName('');
    }
  }, [open]);

  // Reset version selection when agent changes (except during initial edit population)
  useEffect(() => {
    // Skip during initialization to prevent race condition
    if (isInitializingRef.current) return;

    const isInitialEditPopulation =
      isEditing && selectedAgentId === existingRoute?.agent_template_id;
    if (!isInitialEditPopulation) {
      setVersionMode('live');
      setSelectedVersionId('');
    }
  }, [selectedAgentId, isEditing, existingRoute?.agent_template_id]);

  const handleSubmit = async () => {
    const fullEmail = `${emailLocalPart.trim().toLowerCase()}@${domain.name}`;

    await createMutation.mutateAsync({
      email: fullEmail,
      domain_id: domain.id,
      agent_template_id: selectedAgentId,
      agent_id: versionMode === 'version' ? selectedVersionId : null,
      from_name: fromName.trim(),
      team_id: domain.team_id || undefined,
    });

    onOpenChange(false);
  };

  const canSubmit =
    emailLocalPart.trim() &&
    selectedAgentId &&
    (versionMode === 'live' || selectedVersionId) &&
    fromName.trim() &&
    !createMutation.isPending;

  const versionLabel = (v: AgentVersionResponse) => {
    const flag = v.is_live ? ' (live)' : v.version == null ? ' (draft)' : '';
    return v.version == null ? `Draft${flag}` : `Version ${v.version}${flag}`;
  };

  const combinedVersionOptions = [
    { label: 'Follow live version', value: '__live__' },
    ...versions.map((v) => ({ label: versionLabel(v), value: v.id })),
  ];

  const currentVersionValue = versionMode === 'live' ? '__live__' : selectedVersionId || '';

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[480px]">
        <DialogHeader>
          <DialogTitle>{isEditing ? 'Edit email route' : 'Add email route'}</DialogTitle>
          <DialogDescription>
            Configure which agent handles emails sent to this address.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-5 py-4">
          {/* Email Address */}
          <div className="space-y-2">
            <Label htmlFor="email">Email address</Label>
            <div className="flex items-center gap-0">
              <Input
                id="email"
                placeholder="support"
                value={emailLocalPart}
                onChange={(e) => setEmailLocalPart(e.target.value)}
                className="rounded-r-none"
              />
              <div className="flex h-10 items-center rounded-r-md border border-l-0 bg-muted px-3 text-sm text-muted-foreground">
                @{domain.name}
              </div>
            </div>
          </div>

          {/* Agent Selection */}
          <div className="space-y-2">
            <Label>Agent</Label>
            <BodySmall isSecondary>
              Select the multimodal agent that will handle incoming emails.
            </BodySmall>
            <Select
              value={selectedAgentId}
              onValueChange={setSelectedAgentId}
              disabled={agentsLoading}
            >
              <SelectTrigger className="h-11">
                <SelectValue
                  placeholder={agentsLoading ? 'Loading agents...' : 'Select an agent'}
                />
              </SelectTrigger>
              <SelectContent>
                <ScrollArea className="max-h-64">
                  {multiModalAgents?.map((agent: AgentTemplate) => (
                    <SelectItem key={agent.id} value={agent.id} className="py-3">
                      {agent.name}
                    </SelectItem>
                  ))}
                </ScrollArea>
              </SelectContent>
            </Select>
            {!agentsLoading && (!multiModalAgents || multiModalAgents.length === 0) && (
              <BodySmall isSecondary className="text-amber-500">
                No multimodal agents available. Create a multimodal agent first.
              </BodySmall>
            )}
          </div>

          {/* Version Selection */}
          {selectedAgentId && (
            <div className="space-y-2">
              <Label>Agent version</Label>
              <BodySmall isSecondary>
                Choose a specific version to pin, or follow the live version.
              </BodySmall>
              <Select
                value={currentVersionValue}
                onValueChange={(value) => {
                  if (value === '__live__') {
                    setVersionMode('live');
                    setSelectedVersionId('');
                  } else {
                    setVersionMode('version');
                    setSelectedVersionId(value);
                  }
                }}
                disabled={versionsLoading}
              >
                <SelectTrigger className="h-11">
                  <SelectValue
                    placeholder={versionsLoading ? 'Loading versions...' : 'Select version'}
                  />
                </SelectTrigger>
                <SelectContent>
                  <ScrollArea className="max-h-64">
                    {combinedVersionOptions.map((opt) => (
                      <SelectItem key={opt.value} value={opt.value} className="py-3">
                        {opt.label}
                      </SelectItem>
                    ))}
                  </ScrollArea>
                </SelectContent>
              </Select>
            </div>
          )}

          {/* From Name */}
          <div className="space-y-2">
            <Label htmlFor="fromName">From name</Label>
            <Input
              id="fromName"
              placeholder="Support Team"
              value={fromName}
              onChange={(e) => setFromName(e.target.value)}
            />
            <BodySmall isSecondary>Display name shown in reply emails.</BodySmall>
          </div>
        </div>

        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => onOpenChange(false)}
            disabled={createMutation.isPending}
          >
            Cancel
          </Button>
          <Button onClick={handleSubmit} disabled={!canSubmit}>
            {createMutation.isPending ? 'Saving...' : isEditing ? 'Save changes' : 'Add route'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
