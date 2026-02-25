interface CachedLookupOneArgsIface<V> {
  key: string;
  ttl: number;
  fallback?: (key: string) => Promise<V | null>;
  skipCache?: boolean;
}

interface CacheIface<V> {
  getOne(args: CachedLookupOneArgsIface<V>): Promise<V | null>;
  set(key: string, value: V | null, ttl: number): void;
}

export const CachedLookup = <V>(): CacheIface<V> => {
  const cache: Record<string, { value: V | null; expireAt: number }> = {};
  const inflight = new Map<string, Promise<V | null>>();

  const getOne = async (args: CachedLookupOneArgsIface<V>): Promise<V | null> => {
    const now = Date.now();
    const existing = cache[args.key];

    if (args.skipCache !== true && existing != null && existing.expireAt > now) {
      return existing.value;
    }

    if (args.fallback == null) return null;

    const pending = inflight.get(args.key);
    if (pending != null) return pending;

    const promise = args
      .fallback(args.key)
      .then((value) => {
        cache[args.key] = { value, expireAt: Date.now() + args.ttl };
        return value;
      })
      .finally(() => {
        inflight.delete(args.key);
      });
    inflight.set(args.key, promise);
    return promise;
  };

  const set = (key: string, value: V | null, ttl: number): void => {
    cache[key] = { value, expireAt: Date.now() + ttl };
  };

  return { getOne, set };
};
