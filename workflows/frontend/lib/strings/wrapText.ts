// Helper to wrap text to fit within a certain width
export const wrapTextToArray = (
  text: string,
  maxWidth: number = 25,
  maxLines?: number,
): string[] => {
  if (!text) return [''];
  const words = text.split(' ');
  const lines: string[] = [];
  let currentLine = '';

  words.forEach((word) => {
    if (currentLine.length + word.length + 1 <= maxWidth) {
      currentLine += (currentLine ? ' ' : '') + word;
    } else {
      lines.push(currentLine);
      currentLine = word;
    }
  });

  if (currentLine) {
    lines.push(currentLine);
  }

  if (maxLines && lines.length > maxLines) {
    const lastLine = lines[maxLines - 1];
    return [...lines.slice(0, maxLines - 1), lastLine + '...'];
  }

  return lines;
};
