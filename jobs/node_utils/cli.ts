/**
 * CLI wrapper for server-blocknote functions.
 * All operations are batch - pass an array of inputs, get an array of outputs.
 *
 * Usage:
 *   echo '[{"markdown": "# A"}, {"markdown": "# B"}]' | npx tsx cli.ts markdownToBlocks
 *   echo '[{"blocks": [...]}, {"blocks": [...]}]' | npx tsx cli.ts blocksToMarkdown
 *   echo '[{"blocks": [...]}, {"blocks": [...]}]' | npx tsx cli.ts validate
 *
 * Each input is processed independently with error isolation - one bad input
 * doesn't fail the entire batch.
 */

// Set up DOM globals BEFORE importing BlockNote (must happen before dynamic import)
import { JSDOM } from "jsdom";

const dom = new JSDOM("<!DOCTYPE html><html><body></body></html>");
(globalThis as any).document = dom.window.document;
(globalThis as any).window = dom.window;
(globalThis as any).Node = dom.window.Node;
(globalThis as any).HTMLElement = dom.window.HTMLElement;
Object.defineProperty(globalThis, "navigator", {
  value: dom.window.navigator,
  writable: true,
  configurable: true,
});

interface MarkdownToBlocksInput {
  markdown: string;
  availableMentions?: string[];
  availableActions?: string[];
}

interface BlocksToMarkdownInput {
  blocks: unknown[];
}

interface ValidateInput {
  blocks: unknown[];
}

async function readStdin(): Promise<string> {
  const chunks: Buffer[] = [];
  for await (const chunk of process.stdin) {
    chunks.push(chunk);
  }
  return Buffer.concat(chunks).toString("utf-8");
}

function writeOutput(data: unknown): void {
  process.stdout.write(JSON.stringify(data));
}

function writeError(error: string): void {
  process.stdout.write(JSON.stringify({ error }));
  process.exit(1);
}

// Lazy-loaded modules
let serverModule: Awaited<ReturnType<typeof import("./src/index.ts")>> | null = null;

async function getServerModule() {
  if (!serverModule) {
    serverModule = await import("./src/index.ts");
  }
  return serverModule;
}

async function processMarkdownToBlocks(input: MarkdownToBlocksInput) {
  const { markdownToBlocks } = await getServerModule();
  const blocks = await markdownToBlocks(
    input.markdown,
    input.availableMentions,
    input.availableActions
  );
  return { blocks };
}

async function processBlocksToMarkdown(input: BlocksToMarkdownInput) {
  const { blocksToMarkdown } = await getServerModule();
  const markdown = await blocksToMarkdown(input.blocks as any);
  return { markdown };
}

async function processValidate(input: ValidateInput) {
  const { validateForMarkdown } = await getServerModule();
  return validateForMarkdown(input.blocks as any);
}

async function processCommand(command: string, inputs: unknown[]): Promise<unknown[]> {
  const results: unknown[] = [];

  for (const input of inputs) {
    try {
      let result: unknown;

      switch (command) {
        case "markdownToBlocks":
          result = await processMarkdownToBlocks(input as MarkdownToBlocksInput);
          break;
        case "blocksToMarkdown":
          result = await processBlocksToMarkdown(input as BlocksToMarkdownInput);
          break;
        case "validate":
          result = await processValidate(input as ValidateInput);
          break;
        default:
          throw new Error(`Unknown command: ${command}`);
      }

      results.push(result);
    } catch (error) {
      // Per-input error isolation: one bad input doesn't fail the batch
      results.push({
        error: error instanceof Error ? error.message : String(error),
        success: false,
      });
    }
  }

  return results;
}

async function main() {
  const command = process.argv[2];

  if (!command) {
    writeError("Usage: npx tsx cli.ts <command>\nCommands: markdownToBlocks, blocksToMarkdown, validate\nInput: JSON array of objects via stdin");
    return;
  }

  let inputs: unknown[];
  try {
    const stdin = await readStdin();
    const parsed = JSON.parse(stdin);
    if (!Array.isArray(parsed)) {
      writeError("Input must be a JSON array");
      return;
    }
    inputs = parsed;
  } catch (e) {
    writeError(`Failed to parse JSON input: ${e}`);
    return;
  }

  try {
    const results = await processCommand(command, inputs);
    writeOutput(results);
  } catch (e) {
    writeError(`Command failed: ${e}`);
  }
}

main();
