import JSZip from 'jszip';
import { saveAs } from 'file-saver';
import { Agent, SharedPolicyAttachment, BlockNote } from '@/app/(dashboard)/agents/types';
import { sanitizeToFileName } from '@/lib/strings/sanitizeToFileName';
import { toast } from 'sonner';
import { BlockNoteEditor } from '@blocknote/core';
import { appSchema } from '@/lib/blocknote/schema';

export const exportPoliciesMarkdownZip = async (agent: Agent): Promise<void> => {
  if (!agent?.policies) return;
  type AgentPolicies = NonNullable<Agent['policies']>;
  const policies = agent.policies as AgentPolicies;

  const zip = new JSZip();
  const root = zip.folder('Policies');
  if (!root) return;

  // Headless BlockNote editor using app schema for markdown export
  const editor = BlockNoteEditor.create({
    schema: appSchema,
    _headless: true,
  });

  // Helper: convert BlockNote content to Markdown via BlockNote exporter
  const toMarkdown = async (note: BlockNote, label: string): Promise<string> => {
    try {
      return await editor.blocksToMarkdownLossy(note.blocks);
    } catch (e) {
      console.warn(`[Policies Export] Failed to export '${label}' to Markdown`, e);
      // Abort upstream with label so caller can show a single toast
      throw new Error(label);
    }
  };

  try {
    // Brand.md from brand
    if (policies.brand) {
      const md = await toMarkdown(policies.brand as BlockNote, 'Brand');
      root.file('Brand.md', md);
    }

    // Rules.md
    if (policies.rules) {
      const md = await toMarkdown(policies.rules as BlockNote, 'Rules');
      root.file('Rules.md', md);
    }

    // Scenarios/<name>.md
    const scenariosFolder = root.folder('Scenarios');
    if (scenariosFolder && Array.isArray(policies.scenarios)) {
      for (const s of policies.scenarios) {
        const name = sanitizeToFileName(s?.name || 'scenario');
        const md = await toMarkdown(s as BlockNote, `Scenario:${name}`);
        scenariosFolder.file(`${name}.md`, md);
      }
    }

    // Shared Scenarios/<name>.md from shared_policy_attachments
    const sharedScenarios = agent.shared_policy_attachments;
    if (Array.isArray(sharedScenarios) && sharedScenarios.length > 0) {
      const sharedScenariosFolder = root.folder('Shared Scenarios');
      if (sharedScenariosFolder) {
        for (const attachment of sharedScenarios as SharedPolicyAttachment[]) {
          const resolvedVersion = attachment.resolved_version;
          if (!resolvedVersion?.blocks?.length) continue;

          const name = sanitizeToFileName(
            resolvedVersion.name || attachment.template_name || 'shared_scenario',
          );
          const md = await toMarkdown(
            { blocks: resolvedVersion.blocks } as BlockNote,
            `Shared Scenario:${name}`,
          );
          sharedScenariosFolder.file(`${name}.md`, md);
        }
      }
    }

    // Supporting Docs/<name>.md from supporting_docs
    const supportingFolder = root.folder('Supporting Docs');
    if (supportingFolder && Array.isArray(policies.supporting_docs)) {
      for (const d of policies.supporting_docs) {
        const name = sanitizeToFileName(d?.name || 'document');
        const md = await toMarkdown(d as BlockNote, `Document:${name}`);
        supportingFolder.file(`${name}.md`, md);
      }
    }

    const agentName = sanitizeToFileName(
      (agent.agent_template && agent.agent_template.name) || agent.id,
    );
    const blob = await zip.generateAsync({ type: 'blob' });
    saveAs(blob, `${agentName}_Policies.zip`);
  } catch (err: any) {
    const label = err && err.message ? ` (${err.message})` : '';
    toast.error(`Failed to export policies${label}`);
    return;
  }
};
