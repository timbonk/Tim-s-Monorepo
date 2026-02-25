export interface CustomFieldIface {
  id: string;
  name: string;
  description: string;
  fieldType: 'string' | 'selector' | 'number' | 'boolean' | 'object';
  options?: unknown[];
  examples?: unknown[];
  schema?: Record<string, unknown>;
  isPremium?: boolean;
  premiumSystemPrompt?: string;
  premiumUserMessage?: string;
  llmModelConfig?: Record<string, unknown>;
  isMessageLevel?: boolean;
}

export interface BackfillCustomFieldArgsIface {
  orgId: string;
  ticketMedium: string;
  ticketIds: string[];
  customField: CustomFieldIface;
  overwrite?: boolean;
  idToIndex?: Record<string, string>;
  dryRun?: boolean;
  ticketSetId?: string;
}
