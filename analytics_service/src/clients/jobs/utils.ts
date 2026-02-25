import * as VaultClient from 'src/clients/vault/index.js';

interface RequestArgsIface {
  path: string;
  method?: string;
  body?: Record<string, unknown>;
  timeout?: number;
}

interface ResponseIface {
  status: number;
  ok: boolean;
  rawData: string;
}

export const jobsRequest = async (args: RequestArgsIface): Promise<ResponseIface> => {
  const secrets = await VaultClient.getSecrets(['JOBS_URL', 'JOBS_API_TOKEN'] as const);

  const headers: Record<string, string> = { Authorization: `Bearer ${secrets.JOBS_API_TOKEN}` };
  if (args.body != null) headers['Content-Type'] = 'application/json';

  const fetchInit: RequestInit = {
    method: args.method ?? 'GET',
    headers,
    signal: AbortSignal.timeout(args.timeout ?? 10_000),
  };
  if (args.body != null) fetchInit.body = JSON.stringify(args.body);

  const res = await fetch(`${secrets.JOBS_URL}${args.path}`, fetchInit);
  const rawData = await res.text();
  return { status: res.status, ok: res.ok, rawData };
};
