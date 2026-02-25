const FROZEN_EMPTY_ARRAY_BASE = Object.freeze([]) as readonly never[];
const FROZEN_EMPTY_OBJECT_BASE = Object.freeze({}) as Readonly<Record<string, never>>;

export const FROZEN_EMPTY_ARRAY = <T>() => FROZEN_EMPTY_ARRAY_BASE as unknown as T[];
export const FROZEN_EMPTY_OBJECT = <T extends object>() => FROZEN_EMPTY_OBJECT_BASE as unknown as T;
