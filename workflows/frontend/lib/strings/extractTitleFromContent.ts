/**
 * Extracts a title from content by getting the first line or first few words
 * @param content The content to extract a title from
 * @param maxLength The maximum length of the title (default: 50)
 * @returns A string representing the title
 */
export const extractTitleFromContent = (content: string, maxLength: number = 50): string => {
  // Get the first line or first few words
  const firstLine = content.split('\n')[0].trim();

  if (firstLine.length <= maxLength) {
    return firstLine;
  }

  // If first line is too long, get first few words
  const words = firstLine.split(' ');
  let title = '';

  for (const word of words) {
    if ((title + ' ' + word).length <= maxLength) {
      title = title ? `${title} ${word}` : word;
    } else {
      break;
    }
  }

  return title ? `${title}...` : content.substring(0, maxLength) + '...';
};
