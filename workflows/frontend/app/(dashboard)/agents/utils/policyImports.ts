import { Agent, ImportItemKind, MarkdownImportItem, BlockNote } from '../types';
import { isAgentInteractionLocked } from './isAgentInteractionLocked';
import { UserClass } from '@propelauth/react';

/**
 * Get variable names from agent's variable_store_schema
 */
const getAgentVariables = (agent: Agent): string[] => {
  const schema = agent.variable_store_schema;
  if (!schema || typeof schema !== 'object') return [];
  const properties = (schema as any).properties;
  if (!properties || typeof properties !== 'object') return [];
  return Object.keys(properties);
};

/**
 * Get action/code block names from agent's executable_code_blocks
 */
const getAgentActions = (agent: Agent): string[] => {
  const blocks = agent.executable_code_blocks;
  if (!Array.isArray(blocks)) return [];
  return blocks.map((b: any) => b.name).filter(Boolean);
};

/**
 * Converts @variable patterns to mention inline content and action_name() to action inline content.
 * Only converts if the variable/action exists on the agent.
 * Recursively processes all blocks and their content.
 */
const convertInlineReferences = (blocks: any[], agent: Agent): any[] => {
  const validVariables = getAgentVariables(agent);
  const validActions = getAgentActions(agent);

  const processContent = (content: any[]): any[] => {
    if (!Array.isArray(content)) return content;

    const newContent: any[] = [];

    for (const item of content) {
      if (item?.type === 'text' && typeof item.text === 'string') {
        const text = item.text;
        // Combined regex for both @variable and action() patterns
        const combinedRegex = /@([a-zA-Z_][a-zA-Z0-9_]*)|`?([a-zA-Z_][a-zA-Z0-9_]*)\(\)`?/g;
        let lastIndex = 0;
        let match;

        while ((match = combinedRegex.exec(text)) !== null) {
          // Add text before the match
          if (match.index > lastIndex) {
            newContent.push({
              type: 'text',
              text: text.slice(lastIndex, match.index),
              styles: item.styles || {},
            });
          }

          if (match[1]) {
            // @variable pattern
            const varName = match[1];
            if (validVariables.includes(varName)) {
              newContent.push({
                type: 'mention',
                props: { mention: varName },
              });
            } else {
              // Keep as plain text if variable doesn't exist
              console.log(
                `[policyImports] Variable @${varName} not found on agent, keeping as text`,
              );
              newContent.push({
                type: 'text',
                text: match[0],
                styles: item.styles || {},
              });
            }
          } else if (match[2]) {
            // action() pattern
            const actionName = match[2];
            if (validActions.includes(actionName)) {
              newContent.push({
                type: 'action',
                props: { actionName: actionName },
              });
            } else {
              // Keep as plain text if action doesn't exist
              console.log(
                `[policyImports] Action ${actionName}() not found on agent, keeping as text`,
              );
              newContent.push({
                type: 'text',
                text: match[0],
                styles: item.styles || {},
              });
            }
          }

          lastIndex = match.index + match[0].length;
        }

        // Add remaining text
        if (lastIndex < text.length) {
          newContent.push({
            type: 'text',
            text: text.slice(lastIndex),
            styles: item.styles || {},
          });
        }
      } else {
        newContent.push(item);
      }
    }

    return newContent;
  };

  return blocks.map((block) => {
    const newBlock = { ...block };

    if (Array.isArray(newBlock.content)) {
      newBlock.content = processContent(newBlock.content);
    }

    if (Array.isArray(newBlock.children) && newBlock.children.length > 0) {
      newBlock.children = convertInlineReferences(newBlock.children, agent);
    }

    return newBlock;
  });
};

/**
 * Parses markdown into BlockNote blocks by splitting on paragraph breaks first.
 * This prevents section headers from being absorbed into preceding list items.
 */
const parseMarkdownSectionBySection = async (
  editor: { tryParseMarkdownToBlocks: (md: string) => Promise<any[]> },
  markdown: string,
): Promise<any[]> => {
  const sections = markdown.split(/\n\s*\n/);
  const allBlocks: any[] = [];

  for (const section of sections) {
    const trimmed = section.trim();
    if (!trimmed) continue;

    // Strip blockquote prefixes
    const processed = trimmed.replace(/^>\s?/gm, '');
    const blocks = await editor.tryParseMarkdownToBlocks(processed);
    if (blocks?.length) {
      allBlocks.push(...blocks);
    }
  }

  return allBlocks;
};

/**
 * Converts every Markdown blob present in `agent.policies.new_imports` into
 * BlockNote blocks, attaches them to the correct section (scenario, general
 * information, rules, etc.) and clears the queue.
 *
 * It returns `true` if at least one import was processed, `false` otherwise.
 *
 * NOTE: This helper mutates the **in-memory** `agent` object; caller is
 * responsible for persisting the changes (e.g. via `updateAgent`).
 */
export const processPendingImports = async (
  agent: Agent,
  editor: { tryParseMarkdownToBlocks: (md: string) => Promise<any[]> },
  userClass: UserClass | null = null,
): Promise<boolean> => {
  // If the agent isn't a draft or is otherwise locked for editing, skip processing.
  if (isAgentInteractionLocked(agent, userClass)) {
    console.log('Agent is locked, skipping processing of pending imports');
    return false;
  }

  const imports = agent.policies?.new_imports as MarkdownImportItem[] | undefined;

  if (!imports || imports.length === 0) {
    console.log('No pending imports found, skipping processing');
    return false;
  }

  // Ensure the policy containers exist
  if (!agent.policies) {
    throw new Error('Agent is missing policies object – cannot apply imports');
  }

  for (const item of imports) {
    // Parse markdown to blocks
    const rawBlocks = await parseMarkdownSectionBySection(editor, item.markdown);

    // Convert @variable to mention and action_name() to action inline content
    // Only converts if variable/action exists on the agent
    const blocks = convertInlineReferences(rawBlocks, agent);

    switch (item.kind) {
      case ImportItemKind.SCENARIO: {
        const existing = agent.policies.scenarios.find((s) => s.name === item.name);
        if (existing) {
          existing.blocks = blocks;
        } else {
          console.log('Adding new scenario block', item.name);
          agent.policies.scenarios.push({
            name: item.name,
            blocks,
            has_diff_changes: false,
          } as BlockNote);
        }
        break;
      }

      case ImportItemKind.SUPPORTING_DOCS: {
        const existing = agent.policies.supporting_docs.find((d) => d.name === item.name);
        if (existing) {
          existing.blocks = blocks;
        } else {
          console.log('Adding new supporting docs block', item.name);
          agent.policies.supporting_docs.push({
            name: item.name,
            blocks,
            has_diff_changes: false,
          } as BlockNote);
        }
        break;
      }

      case ImportItemKind.RULES: {
        console.log('Adding new rules block', item.name);
        agent.policies.rules = {
          name: item.name,
          blocks,
          has_diff_changes: false,
        } as BlockNote;
        break;
      }

      case ImportItemKind.BRAND: {
        console.log('Adding new brand block', item.name);
        agent.policies.brand = {
          name: item.name,
          blocks,
          has_diff_changes: false,
        } as BlockNote;
        break;
      }

      default:
        console.warn(`processPendingImports: unsupported import kind '${item.kind}'`);
    }
  }

  // Clear the queue so it is not processed again
  agent.policies.new_imports = [];

  return true;
};
