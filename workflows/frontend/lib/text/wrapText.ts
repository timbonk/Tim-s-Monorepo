/**
 * Wraps text into multiple lines based on maximum characters per line.
 * Breaks long words if they exceed the maximum line length.
 *
 * @param text - The text to wrap
 * @param maxCharsPerLine - Maximum characters allowed per line (default: 15)
 * @returns Array of text lines
 *
 * @example
 * wrapText("Hello world", 10) // ["Hello", "world"]
 * wrapText("Verylongword", 5) // ["Veryl", "ongwo", "rd"]
 */
export const wrapText = (text: string, maxCharsPerLine: number = 15): string[] => {
  const words = text.split(' ');
  const lines: string[] = [];
  let currentLine = '';

  words.forEach((word) => {
    // If word itself is longer than max, break it up
    if (word.length > maxCharsPerLine) {
      // Push current line if it has content
      if (currentLine.trim()) {
        lines.push(currentLine.trim());
        currentLine = '';
      }

      // Break the long word into chunks
      for (let i = 0; i < word.length; i += maxCharsPerLine) {
        const chunk = word.substring(i, i + maxCharsPerLine);
        lines.push(chunk);
      }
    } else if (currentLine.length > 0 && currentLine.length + 1 + word.length > maxCharsPerLine) {
      // Current line + word would be too long, start new line
      lines.push(currentLine.trim());
      currentLine = word;
    } else {
      // Add word to current line
      currentLine = currentLine ? `${currentLine} ${word}` : word;
    }
  });

  if (currentLine.trim()) lines.push(currentLine.trim());

  return lines;
};
