/**
 * Redis key registry.
 *
 * Every key builder MUST include a {hashtag} in the returned string so that
 * related keys hash to the same Redis Cluster slot. Keys without a hash tag
 * will be distributed across shards unpredictably, breaking multi-key
 * operations.
 *
 * Keys are organized by Redis data type.
 */

export const Zset = {
  /** Example key — replace or remove when adding real keys. */
  ExampleByTeam: (teamId: string) => `example:{${teamId}}`,
} as const;

export const Hash = {} as const;

export const Str = {} as const;

export const Set = {} as const;

export const List = {} as const;
