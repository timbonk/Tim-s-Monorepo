type ObjectWithKeys = {
  [key: string]: any;
};

/**
 * Compares two objects for equality, with optional keys to exclude from comparison
 * @param obj1 First object to compare
 * @param obj2 Second object to compare
 * @param excludeKeys Optional array of keys to exclude from comparison
 * @returns boolean indicating if objects are different (excluding specified keys)
 */
export const objectChangeValidator = <T extends ObjectWithKeys>(
  obj1: T | null,
  obj2: T | null,
  excludeKeys: string[] = [],
): boolean => {
  if (!obj1 || !obj2) return false;

  const filtered1 = Object.fromEntries(
    Object.entries(obj1).filter(([key]) => !excludeKeys.includes(key)),
  );
  const filtered2 = Object.fromEntries(
    Object.entries(obj2).filter(([key]) => !excludeKeys.includes(key)),
  );

  return JSON.stringify(filtered1) !== JSON.stringify(filtered2);
};
