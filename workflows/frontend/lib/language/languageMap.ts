/**
 * Language utility functions for converting between language names and code prefixes
 */

const LANGUAGE_MAP: Record<string, string> = {
  spanish: 'es-',
  english: 'en-',
  french: 'fr-',
  portuguese: 'pt-',
  german: 'de-',
  italian: 'it-',
  chinese: 'zh-',
  japanese: 'ja-',
  korean: 'ko-',
  arabic: 'ar-',
  russian: 'ru-',
  dutch: 'nl-',
  hindi: 'hi-',
  polish: 'pl-',
};

const REVERSE_LANGUAGE_MAP: Record<string, string> = Object.fromEntries(
  Object.entries(LANGUAGE_MAP).map(([name, code]) => [code, name]),
);

/**
 * Convert language name to language code prefix for searching
 *
 * @param languageName - Language name like 'spanish', 'english', etc.
 * @returns Language code prefix like 'es-', 'en-', etc.
 */
export const getLanguageCodePrefix = (languageName: string): string => {
  return LANGUAGE_MAP[languageName.toLowerCase()] || languageName;
};

/**
 * Convert language code prefix to language name for display
 *
 * @param languageCode - Language code prefix like 'es-', 'en-', etc.
 * @returns Language name like 'Spanish', 'English', etc.
 */
export const getLanguageNameFromCode = (languageCode: string): string => {
  const languageName = REVERSE_LANGUAGE_MAP[languageCode.toLowerCase()];
  if (languageName) {
    // Capitalize first letter
    return languageName.charAt(0).toUpperCase() + languageName.slice(1);
  }
  return languageCode;
};

/**
 * Get all available language names
 *
 * @returns Array of capitalized language names
 */
export const getAvailableLanguageNames = (): string[] => {
  return Object.keys(LANGUAGE_MAP).map((name) => name.charAt(0).toUpperCase() + name.slice(1));
};

/**
 * Get all available language code prefixes
 *
 * @returns Array of language code prefixes
 */
export const getAvailableLanguageCodes = (): string[] => {
  return Object.values(LANGUAGE_MAP);
};
