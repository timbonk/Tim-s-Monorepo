/**
 * Type-safe check if a value is a member of a string enum.
 * Uses Object.values() which is safe for string enums (no reverse mappings).
 */
export const isEnumValue = <T extends Record<string, string>>(
  enumObj: T,
  value: unknown,
): value is T[keyof T] => {
  return Object.values(enumObj).includes(value as T[keyof T]);
};
