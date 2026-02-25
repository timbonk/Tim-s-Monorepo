/**
 * Atlas Tool Handlers
 *
 * Central export point for all Atlas tool handlers.
 * Importing this file automatically registers all handlers with the registry.
 *
 * To add a new handler:
 * 1. Create a new file in this directory (e.g., myTool.ts)
 * 2. Export the handler and auto-register it (see existing handlers)
 * 3. Add an export here
 */

export * from './getPageContext';
export * from './updateTicketsFilter';
