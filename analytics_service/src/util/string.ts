export const parseRealNumber = (x: string): number | null => {
  if (typeof x === 'number') {
    return x;
  }

  if (typeof x !== 'string') {
    return null;
  }

  // Number('') and Number('  ') return 0, which is a JS gotcha
  if (x.trim() === '') {
    return null;
  }

  const res = Number(x);
  if (isNaN(res) || !isFinite(res)) {
    return null;
  }
  return res;
};

export const parseDate = (x: string): Date | null => {
  if (typeof x !== 'string') {
    return null;
  }

  const date = new Date(x);
  if (isNaN(date.getTime())) {
    return null;
  }

  return date;
};

// Strips unicode escapes without killing emojis, should be used in most truncations of user-provided utf-8 strings
export const stripUnicodeEscapes = (x: string): string => {
  const result = (
    typeof x?.toString() !== 'string'
      ? ''
      : JSON.parse(JSON.stringify(x.toString()).replace(/\\u[\da-fA-F]{4}/g, ''))
  )?.toString();
  return typeof result === 'string' ? result : '';
};
