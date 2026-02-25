'use client';

import React, { useEffect, useMemo, useState, useCallback } from 'react';
import { useAtomValue } from 'jotai';
import { selectedAgentAtom, isDevModeAtom, selectedChannelAtom } from '@/jotai/agents';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { getAgent, getAgentVersions } from '@/app/(dashboard)/agents/actions';
import {
  Agent,
  AgentDetailFiles,
  AgentDetailFolders,
  AgentKey,
  DiffSection,
  AgentVersionResponse,
} from '@/app/(dashboard)/agents/types';
import { toast } from 'sonner';
import { TextContainer } from '@/components/containers/TextContainer';
import { Heading5, BodySmall } from '@/components/typography/brand';
import Loading from '@/app/components/base/loading';
import { cleanJsonOutput } from './utils/cleanJSONOutput';
import { SectionDiff } from './components/section-diff';
import { getChangedBlocks } from './utils/getChangedBlocks';
import { DIFF_SECTION_CONFIG, POLICY_CONFIG } from '@/app/(dashboard)/agents/constants';
import { EmptyCard } from '@/app/components/cards/emptyCard';
import { Diff, ChevronDown } from 'lucide-react';
import { sortObjectKeys } from '@/lib/objects/sortObjectKeys';
import { formatVersion } from '@/lib/versions/compareVersions';
import { Loader2 } from 'lucide-react';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Button } from '@/components/ui/button';

interface DiffsProps {
  hideHeader?: boolean;
  previewMode?: boolean;
  onDiffsChange?: (diffs: DiffSection[]) => void;
}

type ComparisonVersion = {
  id: string;
  label: string;
  type: 'live' | 'draft' | 'version';
  version?: number | null;
};

const Diffs = ({ hideHeader = false, previewMode = false, onDiffsChange }: DiffsProps) => {
  const [isLoadingDiffs, setIsLoadingDiffs] = useState(false);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const isDevMode = useAtomValue(isDevModeAtom);
  const channel = useAtomValue(selectedChannelAtom);

  const [compareAgent, setCompareAgent] = useState<Agent | null>(null);
  const [expandedSections, setExpandedSections] = useState<Set<string>>(new Set());
  const [selectedComparisonVersion, setSelectedComparisonVersion] =
    useState<ComparisonVersion | null>(null);
  const [availableVersions, setAvailableVersions] = useState<ComparisonVersion[]>([]);
  const [isLoadingVersions, setIsLoadingVersions] = useState(false);
  const [versionAgents, setVersionAgents] = useState<AgentVersionResponse[]>([]);
  const [versionsPage, setVersionsPage] = useState<number>(1);
  const [totalVersionPages, setTotalVersionPages] = useState<number>(1);
  const [isLoadingMoreVersions, setIsLoadingMoreVersions] = useState(false);

  const toggleSection = (sectionKey: string) => {
    setExpandedSections((prev) => {
      const newSet = new Set(prev);
      if (newSet.has(sectionKey)) {
        newSet.delete(sectionKey);
      } else {
        newSet.add(sectionKey);
      }
      return newSet;
    });
  };

  // (removed) loadAvailableVersions useCallback - logic is now inlined in the effect below to avoid circular deps

  // Helpers for labels
  const formatOneDecimal = (version?: number | string | null): string => {
    if (version === undefined || version === null) return 'Draft';
    return String(version);
  };

  const rightColumnLabel = useMemo(() => {
    if (!selectedAgent) return '';
    if (selectedAgent.is_live) return `Live (${formatOneDecimal(selectedAgent.version)})`;
    if (selectedAgent.is_draft) return 'Draft';
    return `Version ${formatOneDecimal(selectedAgent.version)}`;
  }, [selectedAgent]);

  const leftColumnLabel = useMemo(() => {
    return selectedComparisonVersion?.label ?? 'Baseline';
  }, [selectedComparisonVersion]);

  const diffSections: DiffSection[] = useMemo(() => {
    if (!selectedAgent || !compareAgent) return [];

    const sections: DiffSection[] = [];

    // Process standard sections
    DIFF_SECTION_CONFIG.forEach((config) => {
      let compareAgentValue, selectedAgentValue;

      // Handle nested voice config properties
      if (config.key === AgentKey.SMS_CONFIG) {
        compareAgentValue = compareAgent?.voice_config?.sms_config;
        selectedAgentValue = selectedAgent?.voice_config?.sms_config;
      } else if (config.key === AgentKey.VOICEMAIL_CONFIG) {
        compareAgentValue = compareAgent?.voice_config?.voicemail_config;
        selectedAgentValue = selectedAgent?.voice_config?.voicemail_config;
      } else if (config.key === AgentKey.DWR_CONFIG) {
        compareAgentValue = compareAgent?.voice_config?.dwr_config;
        selectedAgentValue = selectedAgent?.voice_config?.dwr_config;
      } else {
        compareAgentValue = compareAgent[config.key as keyof Agent]; // comparison version
        selectedAgentValue = selectedAgent[config.key as keyof Agent]; // current version
      }

      if (config.key === AgentKey.CODE_BLOCKS) {
        const currentBlocks = Array.isArray(selectedAgentValue) ? selectedAgentValue : [];
        const compareBlocks = Array.isArray(compareAgentValue) ? compareAgentValue : [];
        // Get all unique block names
        const allBlockNames = Array.from(
          new Set([
            ...compareBlocks.map((b: any) => b.name),
            ...currentBlocks.map((b: any) => b.name),
          ]),
        );
        allBlockNames.forEach((blockName) => {
          const compareBlock = compareBlocks.find((b: any) => b.name === blockName) || {};
          const currentBlock = currentBlocks.find((b: any) => b.name === blockName) || {};
          // Ensure code is a multi-line string for line-by-line diff
          const compareBlockForDiff = { ...compareBlock };
          const currentBlockForDiff = { ...currentBlock };
          if (typeof compareBlockForDiff.code === 'string') {
            compareBlockForDiff.code = compareBlockForDiff.code.split('\n');
          }
          if (typeof currentBlockForDiff.code === 'string') {
            currentBlockForDiff.code = currentBlockForDiff.code.split('\n');
          }
          // Only show if there is a difference
          if (JSON.stringify(compareBlockForDiff) !== JSON.stringify(currentBlockForDiff)) {
            sections.push({
              title: `Shared Code: ${blockName}`,
              description: compareBlock.description || currentBlock.description || '',
              folder: config.folder,
              file: config.file,
              section: blockName,
              // Baseline is the selected comparison agent (compareAgent)
              original: cleanJsonOutput('executable_code_blocks', compareBlockForDiff),
              // Current page agent is the modification target
              modified: cleanJsonOutput('executable_code_blocks', currentBlockForDiff),
            });
          }
        });
      } else {
        // Clean the values before comparison to ensure consistent formatting
        // Baseline is the selected comparison agent (compareAgent)
        const cleanedOriginal = cleanJsonOutput(config.key, sortObjectKeys(compareAgentValue));
        // Current page agent is the modification target
        const cleanedModified = cleanJsonOutput(config.key, sortObjectKeys(selectedAgentValue));

        // Only show if there is a difference after cleaning
        if (cleanedOriginal !== cleanedModified) {
          sections.push({
            title: config.title,
            description: config.description,
            folder: config.folder,
            file: config.file,
            section: config.file === AgentDetailFiles.CONVERSATION ? config.section : '',
            original: cleanedOriginal,
            modified: cleanedModified,
          });
        }
      }
    });

    // Process policy sections
    POLICY_CONFIG.forEach((config) => {
      // Baseline is the selected comparison agent (compareAgent)
      const originalBlocks = compareAgent?.policies?.[config.key]?.blocks ?? [];
      // Current page agent is the modification target
      const modifiedBlocks = selectedAgent?.policies?.[config.key]?.blocks ?? [];

      const { original, modified } = getChangedBlocks(originalBlocks, modifiedBlocks);

      if (original || modified) {
        sections.push({
          title: config.title,
          description: config.description,
          folder: config.folder,
          file: config.file,
          section: '',
          original,
          modified,
        });
      }
    });

    // Process scenarios
    const allScenarioNames = Array.from(
      new Set([
        ...(selectedAgent?.policies?.scenarios ?? []).map((s) => s.name),
        ...(compareAgent?.policies?.scenarios ?? []).map((s) => s.name),
      ]),
    );

    allScenarioNames.forEach((scenarioName) => {
      // Baseline is the selected comparison agent (compareAgent)
      const originalScenario =
        compareAgent?.policies?.scenarios?.find((s) => s.name === scenarioName) ?? null;
      // Current page agent is the modification target
      const modifiedScenario =
        selectedAgent?.policies?.scenarios?.find((s) => s.name === scenarioName) ?? null;

      const { original, modified } = getChangedBlocks(
        originalScenario?.blocks ?? [],
        modifiedScenario?.blocks ?? [],
      );

      if (original || modified) {
        sections.push({
          title: `Scenario – ${scenarioName}`,
          description: scenarioName,
          folder: AgentDetailFolders.POLICY_SCENARIOS,
          file: scenarioName,
          section: '',
          original,
          modified,
        });
      }
    });

    // Process shared policy attachments
    const originalSharedPolicies = compareAgent?.shared_policy_attachments ?? [];
    const modifiedSharedPolicies = selectedAgent?.shared_policy_attachments ?? [];

    // Create maps for easy lookup by template_id
    const originalSharedMap = new Map(originalSharedPolicies.map((att) => [att.template_id, att]));
    const modifiedSharedMap = new Map(modifiedSharedPolicies.map((att) => [att.template_id, att]));

    // Get all unique template IDs from both versions
    const allSharedTemplateIds = Array.from(
      new Set([
        ...originalSharedPolicies.map((att) => att.template_id),
        ...modifiedSharedPolicies.map((att) => att.template_id),
      ]),
    );

    allSharedTemplateIds.forEach((templateId) => {
      const originalAttachment = originalSharedMap.get(templateId);
      const modifiedAttachment = modifiedSharedMap.get(templateId);

      // Determine the type of change and prepare blocks for diff
      let changeLabel = '';
      let originalBlocks: any[] = [];
      let modifiedBlocks: any[] = [];

      if (!originalAttachment && modifiedAttachment) {
        // Shared policy was attached
        changeLabel = 'Attached';
        modifiedBlocks = modifiedAttachment.resolved_version?.blocks ?? [];
      } else if (originalAttachment && !modifiedAttachment) {
        // Shared policy was detached
        changeLabel = 'Detached';
        originalBlocks = originalAttachment.resolved_version?.blocks ?? [];
      } else if (originalAttachment && modifiedAttachment) {
        // Check if version changed (content or pin)
        const versionChanged =
          originalAttachment.resolved_version?.id !== modifiedAttachment.resolved_version?.id;
        const pinChanged =
          originalAttachment.pinned_version_id !== modifiedAttachment.pinned_version_id;

        if (versionChanged || pinChanged) {
          changeLabel = pinChanged ? 'Repinned' : 'Updated';
          originalBlocks = originalAttachment.resolved_version?.blocks ?? [];
          modifiedBlocks = modifiedAttachment.resolved_version?.blocks ?? [];
        } else {
          // No change, skip
          return;
        }
      } else {
        return;
      }

      // Use the same getChangedBlocks utility as local scenarios
      const { original, modified } = getChangedBlocks(originalBlocks, modifiedBlocks);

      // Only add section if there are actual block changes
      if (original || modified) {
        const policyName =
          modifiedAttachment?.template_name ?? originalAttachment?.template_name ?? 'Unknown';

        sections.push({
          title: `Shared Policy – ${policyName} (${changeLabel})`,
          description: `${changeLabel} shared policy: ${policyName}`,
          folder: AgentDetailFolders.POLICY_SCENARIOS,
          file: policyName,
          section: '',
          original,
          modified,
        });
      }
    });

    // Process supporting docs documents
    const allDocNames = Array.from(
      new Set([
        ...(selectedAgent?.policies?.supporting_docs ?? []).map((d) => d.name),
        ...(compareAgent?.policies?.supporting_docs ?? []).map((d) => d.name),
      ]),
    );

    allDocNames.forEach((docName) => {
      // Baseline is the selected comparison agent (compareAgent)
      const originalDoc =
        compareAgent?.policies?.supporting_docs?.find((d) => d.name === docName) ?? null;
      // Current page agent is the modification target
      const modifiedDoc =
        selectedAgent?.policies?.supporting_docs?.find((d) => d.name === docName) ?? null;

      const { original, modified } = getChangedBlocks(
        originalDoc?.blocks ?? [],
        modifiedDoc?.blocks ?? [],
      );

      if (original || modified) {
        sections.push({
          title: `Supporting Doc – ${docName}`,
          description: docName,
          folder: AgentDetailFolders.POLICY_SUPPORTING_DOCS,
          file: docName,
          section: '',
          original,
          modified,
        });
      }
    });

    // Enhanced system prompt diff when dev mode is enabled
    if (isDevMode && selectedAgent && compareAgent) {
      // Baseline is the selected comparison agent (compareAgent)
      const systemPromptOriginal = compareAgent.system_prompt || '';
      // Current page agent is the modification target
      const systemPromptModified = selectedAgent.system_prompt || '';

      // Only add if there are actual differences
      if (systemPromptOriginal !== systemPromptModified) {
        sections.push({
          title: 'Final System Prompt',
          description: 'System prompt differences between versions',
          folder: AgentDetailFolders.DEV_MODE,
          file: AgentDetailFiles.SYSTEM_PROMPT,
          section: '',
          original: systemPromptOriginal,
          modified: systemPromptModified,
          devOnly: true,
        });
      }
    }

    return sections;
  }, [selectedAgent, compareAgent, isDevMode]);

  // Filter sections to only include those with actual changes
  const sectionsWithChanges = useMemo(() => {
    return diffSections.filter((section) => section.original !== section.modified);
  }, [diffSections]);

  // Notify parent components of diff changes
  useEffect(() => {
    if (onDiffsChange) {
      onDiffsChange(sectionsWithChanges);
    }
  }, [sectionsWithChanges, onDiffsChange]);

  // Load available versions when agent changes (with cleanup)
  useEffect(() => {
    if (!accessToken || !selectedAgent?.agent_template?.id) {
      setAvailableVersions([]);
      setSelectedComparisonVersion(null);
      return;
    }

    const controller = new AbortController();
    setIsLoadingVersions(true);

    (async () => {
      try {
        // Fetch first page; subsequent pages loaded on demand
        const resp = await getAgentVersions({
          accessToken: accessToken,
          agent_template_id: selectedAgent.agent_template.id,
          page: 1,
          include_ticket_counts: true,
        });
        if (controller.signal.aborted) return;
        const allAgents: AgentVersionResponse[] = resp?.agents ?? [];
        setVersionAgents(allAgents);
        setVersionsPage(1);
        setTotalVersionPages(resp?.pagination?.total_pages ?? 1);

        const versions: ComparisonVersion[] = [];

        // Add Live version (always include if present)
        if (selectedAgent.agent_template.live_agent_id) {
          // Find the live agent version from aggregated pages; fallback to selectedAgent if it's live
          const liveAgent = allAgents?.find(
            (agent: AgentVersionResponse) =>
              agent.id === selectedAgent.agent_template.live_agent_id,
          );
          const liveVersionNumber =
            liveAgent?.version ??
            (selectedAgent.agent_template.live_agent_id === selectedAgent.id
              ? selectedAgent.version
              : undefined);
          versions.push({
            id: selectedAgent.agent_template.live_agent_id,
            label: `Live (${formatVersion(liveVersionNumber)})`,
            type: 'live',
          });
        }

        // Add Draft version (always include if present) — do not show version number
        if (selectedAgent.agent_template.draft_agent_id) {
          // Find the draft agent version from the aggregated pages (not used for label, but left for future)
          const draftAgent = allAgents?.find(
            (agent: AgentVersionResponse) =>
              agent.id === selectedAgent.agent_template.draft_agent_id,
          );
          // Insert Draft before Live to ensure ordering
          const draftEntry: ComparisonVersion = {
            id: selectedAgent.agent_template.draft_agent_id,
            label: `Draft`,
            type: 'draft',
          };
          // Place draft at the front so it's listed before live
          versions.unshift(draftEntry);
        }

        // Add previous versions from loaded pages
        if (allAgents?.length) {
          allAgents.forEach((version: AgentVersionResponse) => {
            if (
              version.id !== selectedAgent.id &&
              version.id !== selectedAgent.agent_template.live_agent_id &&
              version.id !== selectedAgent.agent_template.draft_agent_id
            ) {
              versions.push({
                id: version.id,
                label: `Version ${formatVersion(version.version)}`,
                type: 'version',
                version: version.version,
              });
            }
          });
        }

        if (controller.signal.aborted) return;

        setAvailableVersions(versions);

        // Always update versions when switching agents
        if (versions.length > 0) {
          // Default comparison: prefer Live. If baseline is already Live, fall back to a different version.
          const liveVersion = versions.find((v) => v.type === 'live') || null;
          const draftVersion = versions.find((v) => v.type === 'draft') || null;
          const numericVersions = versions.filter(
            (v) => v.type === 'version' && v.version !== null && v.version !== undefined,
          ) as Array<ComparisonVersion & { version: number }>;
          const lastVersion = numericVersions.length
            ? numericVersions.reduce((acc, cur) => (cur.version > acc.version ? cur : acc))
            : null;

          let defaultCompare: ComparisonVersion | null = null;
          if (liveVersion && liveVersion.id !== selectedAgent.id) {
            defaultCompare = liveVersion;
          } else if (draftVersion && draftVersion.id !== selectedAgent.id) {
            defaultCompare = draftVersion;
          } else if (lastVersion && lastVersion.id !== selectedAgent.id) {
            defaultCompare = lastVersion;
          } else {
            defaultCompare = versions.find((v) => v.id !== selectedAgent.id) || versions[0];
          }

          setSelectedComparisonVersion(defaultCompare);
        } else {
          setSelectedComparisonVersion(null);
        }
      } catch (e) {
        if (!controller.signal.aborted) {
          console.error('Failed to fetch agent versions', e);
          toast.error('Unable to fetch agent versions');
        }
      } finally {
        if (!controller.signal.aborted) {
          setIsLoadingVersions(false);
        }
      }
    })();

    return () => {
      controller.abort();
    };
  }, [accessToken, selectedAgent]);

  // Load more versions (append next page)
  const loadMoreVersions = useCallback(async () => {
    if (!accessToken || !selectedAgent?.agent_template?.id) return;
    if (isLoadingMoreVersions) return;
    const nextPage = versionsPage + 1;
    if (nextPage > totalVersionPages) return;
    setIsLoadingMoreVersions(true);
    try {
      const resp = await getAgentVersions({
        accessToken: accessToken,
        agent_template_id: selectedAgent.agent_template.id,
        page: nextPage,
        include_ticket_counts: true,
      });
      const newAgents = resp?.agents ?? [];
      const allAgents = [...versionAgents, ...newAgents];
      setVersionAgents(allAgents);
      setVersionsPage(nextPage);
      setTotalVersionPages(resp?.pagination?.total_pages ?? totalVersionPages);

      // Rebuild availableVersions list with new agents
      const versions: ComparisonVersion[] = [];

      // Live
      if (selectedAgent.agent_template.live_agent_id) {
        const liveAgent = allAgents.find(
          (a) => a.id === selectedAgent.agent_template.live_agent_id,
        );
        const liveVersionNumber =
          liveAgent?.version ??
          (selectedAgent.agent_template.live_agent_id === selectedAgent.id
            ? selectedAgent.version
            : undefined);
        versions.push({
          id: selectedAgent.agent_template.live_agent_id,
          label: `Live (${formatVersion(liveVersionNumber)})`,
          type: 'live',
        });
      }
      // Draft first
      if (selectedAgent.agent_template.draft_agent_id) {
        versions.unshift({
          id: selectedAgent.agent_template.draft_agent_id,
          label: `Draft`,
          type: 'draft',
        });
      }
      // Previous versions
      allAgents.forEach((v) => {
        if (
          v.id !== selectedAgent.id &&
          v.id !== selectedAgent.agent_template.live_agent_id &&
          v.id !== selectedAgent.agent_template.draft_agent_id
        ) {
          versions.push({
            id: v.id,
            label: `Version ${formatVersion(v.version)}`,
            type: 'version',
            version: v.version,
          });
        }
      });

      setAvailableVersions(versions);
    } catch (e) {
      console.error('Failed to load more versions', e);
      toast.error('Unable to load more versions');
    } finally {
      setIsLoadingMoreVersions(false);
    }
  }, [
    accessToken,
    selectedAgent,
    versionsPage,
    totalVersionPages,
    versionAgents,
    isLoadingMoreVersions,
  ]);

  // Load diffs asynchronously after initial render
  useEffect(() => {
    let mounted = true;
    let timer: ReturnType<typeof setTimeout> | null = null;

    // If either version is missing, clear any stale compareAgent and stop
    if (!accessToken || !selectedAgent || !selectedComparisonVersion) {
      setCompareAgent(null);
      setIsLoadingDiffs(false);
    }

    const compareAgentId = selectedComparisonVersion?.id;
    const currentAgentId = selectedAgent?.id;

    // If invalid ids or comparing the same version, clear compareAgent
    if (!compareAgentId || !currentAgentId || currentAgentId === compareAgentId) {
      setCompareAgent(null);
      setIsLoadingDiffs(false);
    }

    // Small delay to ensure dropdown is rendered first
    // Schedule fetch only if we have valid, distinct versions
    if (accessToken && currentAgentId && compareAgentId && currentAgentId !== compareAgentId) {
      const fetchCompareAgent = async (idToFetch: string) => {
        if (!accessToken) {
          setIsLoadingDiffs(false);
          return;
        }
        // Avoid duplicate fetch if already loaded
        if (compareAgent && compareAgent.id === idToFetch) {
          setIsLoadingDiffs(false);
          return;
        }

        setIsLoadingDiffs(true);
        try {
          const response = await getAgent(
            accessToken,
            idToFetch,
            isDevMode,
            // Use UI channel directly to avoid stale or incorrect derivation
            channel,
          );
          if (response && mounted) {
            setCompareAgent(response);
          }
        } catch (e) {
          if (mounted) {
            console.error('Failed to fetch comparison agent', e);
            toast.error('Unable to fetch agent to compare against');
          }
        } finally {
          if (mounted) {
            setIsLoadingDiffs(false);
          }
        }
      };

      const id = compareAgentId;
      timer = setTimeout(() => {
        void fetchCompareAgent(id);
      }, 100);
    }

    return () => {
      mounted = false;
      if (timer) clearTimeout(timer);
    };
  }, [selectedComparisonVersion, accessToken, isDevMode, channel, selectedAgent]);

  const renderPreview = () => {
    if (isLoadingDiffs) {
      return (
        <div className="h-48 flex items-center justify-center">
          <div className="flex flex-col items-center gap-2">
            <Loader2 className="h-6 w-6 animate-spin text-blue-400" />
            <BodySmall>Loading changes...</BodySmall>
          </div>
        </div>
      );
    }

    if (!sectionsWithChanges || sectionsWithChanges.length === 0) {
      return (
        <div className="items-center justify-center">
          <EmptyCard
            header="No agent changes found"
            description="Your draft agent currently matches your live agent"
            icon={Diff}
          />
        </div>
      );
    }

    return (
      <div>
        <BodySmall className="mb-2" isSecondary={true}>
          Agent Changes
        </BodySmall>
        <div className="relative">
          <div className="h-48 rounded-md overflow-y-auto">
            {sectionsWithChanges?.length > 0 ? (
              <>
                {sectionsWithChanges.map((section, index) => (
                  <SectionDiff
                    key={`${section.folder}_${section.file}_${section.section || ''}`}
                    index={index}
                    isExpanded={expandedSections.has(
                      `${section.folder}_${section.file}_${section.section || ''}`,
                    )}
                    onToggle={(sectionKey) => toggleSection(sectionKey)}
                    sectionKey={`${section.folder}_${section.file}_${section.section || ''}`}
                    {...section}
                  />
                ))}
              </>
            ) : (
              <EmptyCard
                header="No changes available"
                description={
                  selectedAgent?.is_live
                    ? 'Go to any agent to compare it to your live agent'
                    : `Any differences with ${selectedAgent?.agent_template?.live_agent_id ? 'the' : 'a'} live agent will appear here`
                }
                icon={Diff}
              />
            )}
          </div>
        </div>
      </div>
    );
  };

  if (!selectedAgent) {
    return (
      <div className="flex items-center justify-center h-full">
        <BodySmall>No agent selected</BodySmall>
      </div>
    );
  }

  return (
    <div className={`flex flex-col gap-0 ${!hideHeader && 'pb-20'} w-full`}>
      {!hideHeader && (
        <div className="flex items-center justify-between px-2 py-3 border-b bg-background-secondary/30">
          <Heading5 isBorder={false}>Agent changes</Heading5>
          {isLoadingVersions ? (
            <div className="w-32 h-9 flex items-center justify-center">
              <Loader2 className="h-4 w-4 animate-spin" />
            </div>
          ) : (
            <Select
              value={selectedComparisonVersion?.id || ''}
              onValueChange={(value) => {
                const version = availableVersions.find((v) => v.id === value);
                if (version) {
                  setSelectedComparisonVersion(version);
                }
              }}
              disabled={availableVersions.length <= 1}
            >
              <SelectTrigger className="w-32 h-9 border-border/50">
                <SelectValue placeholder="Select" />
              </SelectTrigger>
              <SelectContent className="max-h-64">
                <ScrollArea className="h-full">
                  {availableVersions.map((version) => (
                    <SelectItem key={version.id} value={version.id} className="py-2">
                      {version.label}
                    </SelectItem>
                  ))}
                  {versionsPage < totalVersionPages && (
                    <div className="mt-2 px-2 pt-2 border-t">
                      <Button
                        variant="outline"
                        size="sm"
                        className="h-8 gap-2 w-full justify-center"
                        disabled={!!isLoadingMoreVersions}
                        onMouseDown={(e) => {
                          e.preventDefault();
                          e.stopPropagation();
                        }}
                        onClick={(e) => {
                          e.preventDefault();
                          e.stopPropagation();
                          loadMoreVersions();
                        }}
                      >
                        {isLoadingMoreVersions && <Loader2 className="h-3 w-3 animate-spin" />}
                        Load more versions
                      </Button>
                    </div>
                  )}
                </ScrollArea>
              </SelectContent>
            </Select>
          )}
        </div>
      )}

      {!hideHeader && (
        <div className="flex items-center justify-between px-2 py-2 border-b bg-background-secondary/20 text-xs text-muted-foreground">
          <div className="flex items-center gap-2">
            <span>{leftColumnLabel}</span>
          </div>
          <div className="flex items-center gap-2">
            <span>{rightColumnLabel}</span>
          </div>
        </div>
      )}

      {previewMode ? (
        <div className="px-6 py-4">{renderPreview()}</div>
      ) : (
        <div className="px-2 py-4">
          {isLoadingDiffs && (
            <div className="flex items-center justify-center h-40 w-full">
              <Loading />
            </div>
          )}

          {!isLoadingDiffs && compareAgent && sectionsWithChanges?.length > 0 ? (
            <div className="space-y-4">
              {sectionsWithChanges.map((section, index) => (
                <SectionDiff
                  key={`${section.folder}_${section.file}_${section.section || ''}`}
                  index={index}
                  isExpanded={expandedSections.has(
                    `${section.folder}_${section.file}_${section.section || ''}`,
                  )}
                  onToggle={(sectionKey) => toggleSection(sectionKey)}
                  sectionKey={`${section.folder}_${section.file}_${section.section || ''}`}
                  {...section}
                />
              ))}
            </div>
          ) : (
            <EmptyCard
              header="No changes available"
              description={
                selectedAgent?.is_live
                  ? 'Go to any agent to compare it to your live agent'
                  : `Any differences with ${selectedAgent?.agent_template?.live_agent_id ? 'the' : 'a'} live agent will appear here`
              }
              icon={Diff}
            />
          )}
        </div>
      )}
    </div>
  );
};

export default Diffs;
