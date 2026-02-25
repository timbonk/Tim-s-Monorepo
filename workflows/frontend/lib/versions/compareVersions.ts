/**
 * Compares two semantic version strings
 * Returns -1 if v1 < v2, 0 if v1 == v2, 1 if v1 > v2
 *
 * Examples:
 * compareVersions("1.2", "1.10") returns -1 (1.2 is older than 1.10)
 * compareVersions("2.0", "1.10") returns 1 (2.0 is newer than 1.10)
 * compareVersions("1.5", "1.5") returns 0 (equal)
 */
export const compareVersions = (v1: string | number, v2: string | number): number => {
  // Convert to strings if needed
  const version1 = String(v1);
  const version2 = String(v2);

  // Split version strings into parts
  const parts1 = version1.split('.').map((part) => parseInt(part, 10) || 0);
  const parts2 = version2.split('.').map((part) => parseInt(part, 10) || 0);

  // Pad arrays to same length
  const maxLength = Math.max(parts1.length, parts2.length);
  while (parts1.length < maxLength) parts1.push(0);
  while (parts2.length < maxLength) parts2.push(0);

  // Compare each part
  for (let i = 0; i < maxLength; i++) {
    if (parts1[i] < parts2[i]) return -1;
    if (parts1[i] > parts2[i]) return 1;
  }

  return 0; // versions are equal
};

/**
 * Formats a version for display. Returns 'Draft' for null/undefined values.
 */
export const formatVersion = (version: string | number | null | undefined): string => {
  if (version === null || version === undefined) return 'Draft';
  return version.toString();
};

/**
 * Returns true if v1 is older than v2 (v1 < v2)
 */
export const isOlderVersion = (v1: string | number, v2: string | number): boolean => {
  return compareVersions(v1, v2) < 0;
};

/**
 * Returns true if v1 is newer than v2 (v1 > v2)
 */
export const isNewerVersion = (v1: string | number, v2: string | number): boolean => {
  return compareVersions(v1, v2) > 0;
};

/** Sort versions: drafts (version=null) first, then committed descending. */
export function sortVersionsDraftFirst<T extends { version: number | null }>(versions: T[]): T[] {
  return [...versions].sort((a, b) => {
    if (a.version === null) return -1;
    if (b.version === null) return 1;
    return b.version - a.version;
  });
}
