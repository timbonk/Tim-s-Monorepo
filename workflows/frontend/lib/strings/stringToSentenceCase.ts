// Converts a string to sentence case, handling underscores and special cases
export const stringToSentenceCase = (str: string | null | undefined): string => {
  try {
    if (!str) return '';

    return str
      .toString()
      .replace(/_/g, ' ') // Replace underscores with spaces
      .toLowerCase() // Convert entire string to lowercase first
      .replace(/^\w/, (c) => c.toUpperCase()) // Capitalize only the first character
      .replace(/\bid\b/gi, 'ID') // Replace any standalone "id" with "ID"
      .replace(/\bai\b/gi, 'AI') // Replace any standalone "id" with "ID"
      .replace(/\bdwr\b/gi, 'DWR') // Preserve DWR acronym casing
      .replace(/\bapi(s?)\b/gi, (match, p1) => 'API' + (p1 ? 's' : '')); // Replace "api" or "apis" with "API" or "APIs"
  } catch (e) {
    // Return original string if any error occurs
    return str?.toString() || '';
  }
};
