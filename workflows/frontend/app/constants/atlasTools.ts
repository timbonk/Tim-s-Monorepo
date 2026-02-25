/** Client-side tools executed in the browser via WebSocket */
export enum AtlasClientSideTool {
  GET_PAGE_CONTEXT = 'get_page_context',
  UPDATE_TICKETS_FILTER = 'update_tickets_filter',
}

/** Server-side tools executed on the backend */
export enum AtlasServerSideTool {
  QUERY_TICKET_DATA = 'query_ticket_data',
  RUN_PYTHON = 'run_python_code',
  DRY_RUN_CUSTOM_FIELDS = 'dry_run_custom_fields',
}

export type AtlasTool = AtlasClientSideTool | AtlasServerSideTool;

/** Reference types for Atlas user references */
export enum AtlasReferenceType {
  TICKET = 'ticket',
  GRAPH = 'graph',
  CUSTOM = 'custom',
}

/** Reference section types for metadata clicked_section field */
export enum AtlasReferenceSection {
  AGENT = 'agent',
  STATUS = 'status',
  TAGS = 'tags',
}

/** Type-safe mapping of tools to their response shapes */
export type ToolResponseMap = {
  [AtlasClientSideTool.GET_PAGE_CONTEXT]: never;
  [AtlasClientSideTool.UPDATE_TICKETS_FILTER]: { ticket_ids: string[] };
  [AtlasServerSideTool.QUERY_TICKET_DATA]: never;
  [AtlasServerSideTool.RUN_PYTHON]: unknown;
  [AtlasServerSideTool.DRY_RUN_CUSTOM_FIELDS]: unknown;
};
