import {
  SecretsManagerClient,
  GetSecretValueCommand,
  BatchGetSecretValueCommand,
} from '@aws-sdk/client-secrets-manager';
import * as Util from 'src/util/index.js';
import { logger } from 'src/logger.js';
import { ENVIRONMENT } from 'src/constants/Environment.js';

const FALLBACK_REGION = 'us-west-2';

const primaryClient = new SecretsManagerClient({});
const fallbackClient = new SecretsManagerClient({ region: FALLBACK_REGION });
const env = ENVIRONMENT;
const TTL_MS = 300_000;
const cache = Util.Cache.CachedLookup<string>();

const fetchSecret = async (name: string): Promise<string | null> => {
  const secretId = `${env}/${name}`;
  try {
    const response = await primaryClient.send(new GetSecretValueCommand({ SecretId: secretId }));
    return response.SecretString ?? null;
  } catch (err) {
    logger.warn(
      { err, secretId, fallbackRegion: FALLBACK_REGION },
      'primary region failed, falling back',
    );
    const response = await fallbackClient.send(new GetSecretValueCommand({ SecretId: secretId }));
    return response.SecretString ?? null;
  }
};

export const getSecret = async (name: string): Promise<string> => {
  const value = await cache.getOne({
    key: name,
    ttl: TTL_MS,
    fallback: fetchSecret,
  });
  if (value == null) {
    throw new Error(`Secret not found: ${name}`);
  }
  return value;
};

const BATCH_LIMIT = 20;

const fetchSecretsBatch = async (
  secretIds: string[],
  client: SecretsManagerClient,
): Promise<Map<string, string>> => {
  const result = new Map<string, string>();
  const command = new BatchGetSecretValueCommand({ SecretIdList: secretIds });
  const response = await client.send(command);

  if (response.Errors != null && response.Errors.length > 0) {
    logger.warn({ errors: response.Errors }, 'batch secret fetch had partial errors');
  }

  for (const entry of response.SecretValues ?? []) {
    if (entry.Name != null && entry.SecretString != null) {
      result.set(entry.Name, entry.SecretString);
    }
  }

  return result;
};

// TODO: CachedLookup only supports single-key getOne with inflight dedup — this batch path
// bypasses that, so concurrent getSecrets/getSecret calls for overlapping keys can issue
// redundant fetches. Add a batch-aware getMany to CachedLookup that deduplicates per-key.
export const getSecrets = async <K extends string>(
  names: readonly K[],
): Promise<Record<K, string>> => {
  // Check cache first, collect misses
  const result = {} as Record<K, string>;
  const uncached: K[] = [];

  for (const name of names) {
    const cached = await cache.getOne({ key: name, ttl: TTL_MS });
    if (cached != null) {
      result[name] = cached;
    } else {
      uncached.push(name);
    }
  }

  if (uncached.length === 0) return result;

  // Batch fetch uncached secrets, chunking at the 20-secret API limit
  const secretIds = uncached.map((name) => `${env}/${name}`);
  const fetched = new Map<string, string>();

  for (let i = 0; i < secretIds.length; i += BATCH_LIMIT) {
    const chunk = secretIds.slice(i, i + BATCH_LIMIT);
    let batch: Map<string, string>;
    try {
      batch = await fetchSecretsBatch(chunk, primaryClient);
    } catch (err) {
      logger.warn(
        { err, secretIds: chunk, fallbackRegion: FALLBACK_REGION },
        'primary region batch fetch failed, falling back',
      );
      batch = await fetchSecretsBatch(chunk, fallbackClient);
    }
    for (const [k, v] of batch) {
      fetched.set(k, v);
    }
  }

  // Map results back to names and populate cache
  for (const name of uncached) {
    const secretId = `${env}/${name}`;
    const value = fetched.get(secretId);
    if (value == null) {
      throw new Error(`Secret not found: ${name}`);
    }
    cache.set(name, value, TTL_MS);
    result[name] = value;
  }

  return result;
};
