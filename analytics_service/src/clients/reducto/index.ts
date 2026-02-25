import { z } from 'zod';
import { getSecret } from 'src/clients/vault/index.js';
import { logger } from 'src/logger.js';
import * as Util from 'src/util/index.js';

const REDUCTO_BASE_URL = 'https://platform.reducto.ai';
const TIMEOUT_MS = 600_000;

// -- Schemas --

const UploadResponseSchema = z.object({
  file_id: z.string(),
  presigned_url: z.string().nullable().optional(),
});

const ChunkSchema = z.object({
  content: z.string(),
  embed: z.string().nullable().optional(),
  enriched: z.string().nullable().optional(),
});

const FullResultInnerSchema = z.object({
  type: z.literal('full'),
  chunks: z.array(ChunkSchema),
});

const UrlResultInnerSchema = z.object({
  type: z.literal('url'),
  url: z.string(),
  result_id: z.string().optional(),
});

const ResultInnerSchema = z.union([FullResultInnerSchema, UrlResultInnerSchema]);

const ParseResponseSchema = z.object({
  result: ResultInnerSchema,
});

// -- Types --

interface FileInputIface {
  name: string;
  buffer: Uint8Array<ArrayBuffer>;
  extension: string;
}

interface GetMarkdownOptionsIface {
  chunkSize?: number;
}

// -- Helpers --

const upload = async (file: FileInputIface, apiKey: string): Promise<string> => {
  const url = new URL('/upload', REDUCTO_BASE_URL);
  url.searchParams.set('extension', file.extension);

  const formData = new FormData();
  formData.append('file', new Blob([file.buffer]), file.name);

  const response = await fetch(url, {
    method: 'POST',
    headers: { Authorization: `Bearer ${apiKey}` },
    body: formData,
    signal: AbortSignal.timeout(TIMEOUT_MS),
  });

  if (!response.ok) {
    const body = await response.text();
    throw new Error(`Reducto upload failed (${response.status}): ${body}`);
  }

  const text = await response.text();
  const json = Util.Json.parseJsonResponse(text, 'Reducto upload');
  const data = UploadResponseSchema.parse(json);
  return data.file_id;
};

const resolveResultInner = async (
  data: z.infer<typeof ResultInnerSchema>,
): Promise<z.infer<typeof FullResultInnerSchema>> => {
  if (data.type !== 'url') {
    return data;
  }

  const urlResponse = await fetch(data.url, {
    signal: AbortSignal.timeout(TIMEOUT_MS),
  });

  if (!urlResponse.ok) {
    const body = await urlResponse.text();
    throw new Error(`Reducto presigned URL fetch failed (${urlResponse.status}): ${body}`);
  }

  const urlText = await urlResponse.text();
  const json = Util.Json.parseJsonResponse(urlText, 'Reducto presigned URL');
  const resolved = ResultInnerSchema.parse(json);
  return resolveResultInner(resolved);
};

const parse = async (
  fileId: string,
  apiKey: string,
  options?: GetMarkdownOptionsIface,
): Promise<z.infer<typeof FullResultInnerSchema>> => {
  const url = new URL('/parse', REDUCTO_BASE_URL);

  const body: Record<string, unknown> = {
    input: fileId,
    formatting: { table_output_format: 'md' },
  };

  if (options?.chunkSize != null) {
    body.retrieval = {
      chunking: { chunk_mode: 'variable', chunk_size: options.chunkSize },
    };
  }

  const response = await fetch(url, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${apiKey}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(TIMEOUT_MS),
  });

  if (!response.ok) {
    const body = await response.text();
    throw new Error(`Reducto parse failed (${response.status}): ${body}`);
  }

  const text = await response.text();
  const json = Util.Json.parseJsonResponse(text, 'Reducto parse');
  const data = ParseResponseSchema.parse(json);
  return resolveResultInner(data.result);
};

export const getMarkdown = async (
  file: FileInputIface,
  options?: GetMarkdownOptionsIface,
): Promise<string> => {
  const apiKey = await getSecret('REDUCTO_API_KEY');

  logger.info({ fileName: file.name, extension: file.extension }, 'uploading file to Reducto');
  const fileId = await upload(file, apiKey);

  logger.info({ fileName: file.name, fileId }, 'parsing file with Reducto');
  const result = await parse(fileId, apiKey, options);

  const markdown = result.chunks
    .map((chunk) => chunk.content.replace(/^#{1,6} .+\(cont\.\)\s*\n*/gm, ''))
    .join('\n\n');

  logger.info(
    { fileName: file.name, chunkCount: result.chunks.length },
    'Reducto markdown extraction complete',
  );

  return markdown;
};

export type { FileInputIface };
