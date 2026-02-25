'use client';

import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';
import { AgentTemplate } from '@/app/(dashboard)/agents/types';
import { MobileNumber } from '../../types';
import { useUpdateMobileNumber, useAgentVersions } from '../../page.state';
import { AgentSelector } from '../selectors/AgentSelector';
import { useState, useEffect, useMemo, useRef } from 'react';
import { AgentType, AgentVersionResponse } from '@/app/(dashboard)/agents/types';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { VersionSelector, VersionSelectionMode } from '../selectors/VersionSelector';
import CodeEditor from '@/components/inputs/CodeEditor';
import { toast } from 'sonner';
import {
  DEFAULT_INITIALIZATION_VALUES_DESCRIPTION,
  DEFAULT_INITIALIZATION_VALUES_HEADER,
} from '../../constants';
import { BodySmall } from '@/components/typography/brand';
import { DescriptionInput } from '../DescriptionInput';

interface EditAgentDialogProps {
  isOpen: boolean;
  onClose: () => void;
  mobileNumber: MobileNumber;
  agents: AgentTemplate[];
  usedAgentIds: string[];
}

const EditAgentDialog = ({
  isOpen,
  onClose,
  mobileNumber,
  agents,
  usedAgentIds,
}: EditAgentDialogProps) => {
  const [selectedAgent, setSelectedAgent] = useState<AgentTemplate>(() => {
    // Find template by name since we know that's correct
    const template = agents.find((a) => a.name === mobileNumber.agent_name);
    return (
      template ||
      ({
        id: mobileNumber.id,
        latest_version: mobileNumber.agent_id!,
        name: mobileNumber.agent_name!,
        agent_type: AgentType.VOICE,
      } as AgentTemplate)
    );
  });

  const isMember = useIsMemberRole();
  const [selectedVersion, setSelectedVersion] = useState<AgentVersionResponse | undefined>();
  const [versionMode, setVersionMode] = useState<VersionSelectionMode>(
    mobileNumber.agent_version_id ? 'version' : 'live',
  );
  const [defaultsText, setDefaultsText] = useState<string>(() => {
    try {
      const val = mobileNumber?.default_initialization_values || {};
      return JSON.stringify(val, null, 2);
    } catch {
      return '{}';
    }
  });
  const [description, setDescription] = useState<string>(() => {
    return mobileNumber?.description || '';
  });

  const { data } = useAgentVersions(selectedAgent?.id);

  const versions = data?.agents || [];

  const sortedVersions = useMemo(() => {
    if (!versions) return [];
    const sorted = [...versions].sort((a, b) => {
      // Place drafts (null version) last, then sort by version descending
      if (a.version == null && b.version == null) return 0;
      if (a.version == null) return 1;
      if (b.version == null) return -1;
      return b.version - a.version;
    });
    return sorted;
  }, [versions]);

  const updatedUsedAgentIds = useMemo(() => {
    // Filter out both the current agent and the originally assigned agent
    return usedAgentIds.filter(
      (id) => id !== selectedAgent.latest_version && id !== mobileNumber.agent_id,
    );
  }, [usedAgentIds, selectedAgent.latest_version, mobileNumber.agent_id]);

  useEffect(() => {
    if (sortedVersions.length) {
      // Find the current version if it exists in the versions list
      const currentVersion = sortedVersions.find(
        (v) => v.id === (mobileNumber.agent_version_id || mobileNumber.agent_id),
      );
      // Set to current version if found, otherwise highest version
      setSelectedVersion(currentVersion || sortedVersions[0]);
    }
  }, [sortedVersions, mobileNumber.agent_id, mobileNumber.agent_version_id]);

  const { mutateAsync: updateNumber, isPending: isSaving } = useUpdateMobileNumber();

  // Initial baselines to detect changes
  const initialAgentTemplateIdRef = useRef<string | undefined>(selectedAgent?.id);
  // Reset the baseline only when switching to a different mobile number
  useEffect(() => {
    initialAgentTemplateIdRef.current = selectedAgent?.id;
  }, [mobileNumber.id]);

  // Ensure selectedAgent defaults to the current mobile number's agent when switching numbers
  useEffect(() => {
    if (!agents || agents.length === 0) return;
    const byName = mobileNumber.agent_name
      ? agents.find((a) => a.name === mobileNumber.agent_name)
      : undefined;
    if (byName) setSelectedAgent(byName);
  }, [mobileNumber.id, mobileNumber.agent_name, agents]);
  const initialDefaultsText = useMemo(() => {
    try {
      const val = mobileNumber?.default_initialization_values || {};
      return JSON.stringify(val, null, 2);
    } catch {
      return '{}';
    }
  }, [mobileNumber]);
  const initialDescription = useMemo(() => mobileNumber?.description || '', [mobileNumber]);
  const initialVersionMode = useMemo(
    () => (mobileNumber.agent_version_id ? 'version' : ('live' as VersionSelectionMode)),
    [mobileNumber.agent_version_id],
  );
  const initialVersionId = useMemo(
    () => mobileNumber.agent_version_id || undefined,
    [mobileNumber.agent_version_id],
  );

  const hasChanges = useMemo(() => {
    const defaultsChanged = defaultsText !== initialDefaultsText;
    const descriptionChanged = description !== initialDescription;
    const modeChanged = versionMode !== initialVersionMode;
    const versionChanged = versionMode === 'version' && selectedVersion?.id !== initialVersionId;
    const agentChanged = selectedAgent?.id !== initialAgentTemplateIdRef.current;

    return defaultsChanged || descriptionChanged || modeChanged || versionChanged || agentChanged;
  }, [
    defaultsText,
    initialDefaultsText,
    description,
    initialDescription,
    versionMode,
    initialVersionMode,
    selectedVersion?.id,
    initialVersionId,
    selectedAgent?.id,
  ]);

  async function handleSave() {
    if (!selectedVersion && versionMode === 'version') return;
    try {
      // Parse defaults JSON
      let defaults: Record<string, any> | undefined = undefined;
      const trimmed = (defaultsText || '').trim();
      if (trimmed.length > 0) {
        try {
          const parsed = JSON.parse(trimmed);
          if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
            defaults = parsed;
          } else {
            toast.error('Default initialization values must be a JSON object');
            return;
          }
        } catch (e) {
          toast.error('Invalid JSON for default initialization values');
          return;
        }
      }
      await updateNumber({
        numberId: mobileNumber.id!,
        agentTemplateId: selectedVersion?.agent_template.id || selectedAgent.id,
        agentName: selectedVersion?.agent_template.name || selectedAgent.name,
        agentId: versionMode === 'version' ? selectedVersion?.id : undefined,
        defaultInitializationValues: defaults,
        description: description,
      });
      onClose();
    } catch (error) {
      console.log(error);
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Edit Agent</DialogTitle>
        </DialogHeader>
        <div className="py-4 space-y-8">
          <AgentSelector
            agents={agents}
            selectedAgent={selectedAgent}
            onSelect={(agent) => {
              setSelectedAgent(agent);
              setVersionMode('live');
              setSelectedVersion(undefined);
            }}
          />
          <VersionSelector
            versions={sortedVersions}
            selectedMode={versionMode}
            selectedVersionId={selectedVersion?.id}
            onSelect={(mode, versionId) => {
              setVersionMode(mode);
              if (mode === 'version') {
                const v = sortedVersions.find((x) => x.id === versionId);
                setSelectedVersion(v);
              } else {
                setSelectedVersion(undefined);
              }
            }}
          />
          <DescriptionInput value={description} onChange={setDescription} />
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <div className="space-y-1">
                <h3 className="font-medium">{DEFAULT_INITIALIZATION_VALUES_HEADER}</h3>
                <BodySmall isSecondary={true}>
                  {DEFAULT_INITIALIZATION_VALUES_DESCRIPTION}
                </BodySmall>
              </div>
            </div>
            <div className="h-[260px]">
              <CodeEditor
                value={defaultsText}
                onChange={setDefaultsText}
                language="json"
                className="h-full"
                placeholder={'{\n  "customer_name": "John Doe"\n}'}
              />
            </div>
          </div>
        </div>
        <DialogFooter className="flex flex-col-reverse sm:flex-row">
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button
            onClick={handleSave}
            disabled={
              isMember || isSaving || !hasChanges || (versionMode === 'version' && !selectedVersion)
            }
          >
            {isSaving ? 'Saving...' : 'Save'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default EditAgentDialog;
