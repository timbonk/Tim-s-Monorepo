export interface BlockNoteIface {
  name: string;
  blocks: Record<string, unknown>[];
}

export interface PolicyDiffIface {
  oldBlockIds: string[];
  newBlockIds: string[] | null;
  newMarkdown: string | null;
  file: string;
  folder: string;
}

export interface MarkdownImportItemIface {
  name: string;
  kind: 'scenario' | 'supporting_docs' | 'rules' | 'brand';
  markdown: string;
}

export interface AgentPolicyIface {
  id: string;
  hasPolicyChanges: boolean;
  scenarios: BlockNoteIface[];
  supportingDocs: BlockNoteIface[];
  rules: BlockNoteIface;
  brand: BlockNoteIface;
  overrides: BlockNoteIface;
  diffs: PolicyDiffIface[];
  newImports: MarkdownImportItemIface[];
}

export interface PolicyUpdateRequestIface {
  agentId: string;
  orgId: string;
  orgName: string;
  agentType: string;
  currentSystemPrompt: string;
  oldPolicy: AgentPolicyIface;
  newPolicy: AgentPolicyIface;
  variableStoreSchema: Record<string, unknown>;
  actions: Record<string, unknown>[];
  executableCodeBlocks: Record<string, unknown>[];
  transferReasons?: Record<string, unknown>[];
  sectionalConfigEnabled: boolean;
}
