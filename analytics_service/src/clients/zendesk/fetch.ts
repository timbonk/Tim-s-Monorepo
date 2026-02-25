import { logger } from 'src/logger.js';
import * as Util from 'src/util/index.js';

const TIMEOUT_MS = 30_000;
const SUBDOMAIN_RE = /^[a-z\d](?:[a-z\d-]*[a-z\d])?$/i;

const assertValidSubdomain = (subdomain: string): void => {
  if (!SUBDOMAIN_RE.test(subdomain)) {
    throw new Error(`Invalid Zendesk subdomain: ${subdomain}`);
  }
};

export interface ZendeskFetchArgsIface {
  subdomain: string;
  accessToken?: string;
  path: string;
  method?: string;
  body?: Record<string, unknown>;
  params?: Record<string, string>;
  label: string;
}

export const zendeskFetch = async (args: ZendeskFetchArgsIface): Promise<unknown> => {
  assertValidSubdomain(args.subdomain);
  const method = args.method ?? 'GET';
  const url = new URL(`https://${args.subdomain}.zendesk.com${args.path}`);

  if (args.params != null) {
    for (const [key, value] of Object.entries(args.params)) {
      url.searchParams.set(key, value);
    }
  }

  const headers: Record<string, string> = {};

  if (args.accessToken != null) {
    headers.Authorization = `Bearer ${args.accessToken}`;
  }

  let fetchBody: string | null = null;

  if (args.body != null) {
    headers['Content-Type'] = 'application/json';
    fetchBody = JSON.stringify(args.body);
  }

  logger.info({ method, url: url.toString() }, args.label);

  const fetchOpts: RequestInit = { method, headers, signal: AbortSignal.timeout(TIMEOUT_MS) };
  if (fetchBody != null) {
    fetchOpts.body = fetchBody;
  }

  const response = await fetch(url, fetchOpts);

  if (!response.ok) {
    const body = await response.text();
    throw new Error(`${args.label} failed (${response.status}): ${body}`);
  }

  const text = await response.text();
  return Util.Json.parseJsonResponse(text, args.label);
};
