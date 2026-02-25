import React from 'react';
import type { AttachedAgent, SharedPolicyTemplate } from './types';
import type { SessionTeamInfo } from '@/types/teams';
import { BlockNoteEditor } from '@blocknote/core';
import { appSchema, type AppPartialBlock, type AppBlockNoteEditor } from '@/lib/blocknote/schema';

// ============================================================================
// BlockNote Utilities
// ============================================================================

// Singleton editor instance for markdown conversion
let headlessEditor: AppBlockNoteEditor | null = null;

const getHeadlessEditor = (): AppBlockNoteEditor => {
  if (!headlessEditor) {
    headlessEditor = BlockNoteEditor.create({
      schema: appSchema,
      _headless: true,
    });
  }
  return headlessEditor;
};

/**
 * Convert BlockNote blocks to markdown text for display/comparison
 * Uses the official BlockNote markdown exporter with full spec support
 */
export const blocksToMarkdown = async (blocks: AppPartialBlock[]): Promise<string> => {
  if (!blocks || blocks.length === 0) return '';

  try {
    const editor = getHeadlessEditor();
    return await editor.blocksToMarkdownLossy(blocks);
  } catch (error) {
    console.warn('Failed to convert blocks to markdown:', error);
    return '';
  }
};

// ============================================================================
// Agent Consolidation Utilities
// ============================================================================

export interface ConsolidatedAgent {
  templateId: string;
  agentName: string;
  versions: AttachedAgent[];
}

/**
 * Group agents by agent_name and sort versions (live first, then draft)
 * Used for displaying agents in collapsible groups - each agent can have multiple versions
 */
export const consolidateAgentVersions = (agents: AttachedAgent[]): ConsolidatedAgent[] => {
  const groups = new Map<string, AttachedAgent[]>();

  agents.forEach((agent) => {
    const key = agent.agent_name;
    if (!groups.has(key)) {
      groups.set(key, []);
    }
    groups.get(key)!.push(agent);
  });

  return Array.from(groups.entries()).map(([agentName, agentList]) => ({
    templateId: agentList[0].template_id,
    agentName,
    versions: agentList.sort((a, b) => {
      // Sort: live first, then draft, then in experiment, then rest
      if (a.is_live && !b.is_live) return -1;
      if (!a.is_live && b.is_live) return 1;
      if (a.is_draft && !b.is_draft) return -1;
      if (!a.is_draft && b.is_draft) return 1;
      if (a.is_in_experiment && !b.is_in_experiment) return -1;
      if (!a.is_in_experiment && b.is_in_experiment) return 1;
      return 0;
    }),
  }));
};

/**
 * Get outdated agents that are pinned to old versions
 * Excludes auto-tracking agents (pinned_version_id === null)
 */
export const getOutdatedAgents = (agents: AttachedAgent[] | undefined): AttachedAgent[] => {
  if (!agents) return [];
  return agents.filter((agent) => !agent.is_using_latest && agent.pinned_version_id !== null);
};

// ============================================================================
// Template Filtering Utilities
// ============================================================================

/**
 * Filter shared policy templates to only those that can be attached to an agent
 * Used in both AttachSharedScenarioDialog and agent detail sidebar
 *
 * @param templates - All shared policy templates
 * @param activeTeamId - Current team context (for team scoping)
 * @param attachedTemplateIds - Set of already attached template IDs
 * @param localScenarioNames - Set of local scenario names (to prevent collisions)
 * @returns Filtered array of attachable templates
 */
export const getAttachableTemplates = (
  templates: SharedPolicyTemplate[],
  activeTeamId: string | null | undefined,
  attachedTemplateIds: Set<string>,
  localScenarioNames: Set<string>,
): SharedPolicyTemplate[] => {
  return (
    templates
      .filter((t) => t.policy_type === 'SCENARIO')
      // Filter to active team only (all templates are now team-scoped)
      .filter((t) => activeTeamId && String(t.team_id) === String(activeTeamId))
      // Prevent attaching a shared template whose name collides with a local scenario
      .filter((t) => !localScenarioNames.has((t?.name || '').trim().toLowerCase()))
      // Prevent attaching already attached templates
      .filter((t) => !attachedTemplateIds.has(t.id))
  );
};

// ============================================================================
// Team Display Utilities
// ============================================================================

/**
 * Get the display name for a policy's team.
 * All policies are team-scoped.
 */
export const getTeamDisplayName = (
  teamId: string | null | undefined,
  availableTeams: SessionTeamInfo['available_teams'],
): string => {
  if (!teamId) {
    return 'Unknown Team';
  }
  const team = availableTeams.find((t) => t.id === teamId);
  return team?.name || teamId;
};

// ============================================================================
// Markdown Formatting Utilities
// ============================================================================

/**
 * Parse markdown bold syntax (**text**) into React elements
 * @example "Hello **world**" → "Hello " + <strong>world</strong>
 */
export const parseBoldMarkdown = (text: string): (string | React.ReactNode)[] => {
  const parts: (string | React.ReactNode)[] = [];
  const regex = /\*\*([^*]+)\*\*/g;
  let lastIndex = 0;
  let match;

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push(text.substring(lastIndex, match.index));
    }
    parts.push(
      <strong key={`bold-${match.index}`} className="font-semibold text-primary">
        {match[1]}
      </strong>,
    );
    lastIndex = regex.lastIndex;
  }

  if (lastIndex < text.length) {
    parts.push(text.substring(lastIndex));
  }

  return parts.length === 0 ? [text] : parts;
};
