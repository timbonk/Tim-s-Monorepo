export const isValidUrl = (urlString: string) => {
  try {
    const url = new URL(urlString);
    return (
      (url.protocol === 'http:' || url.protocol === 'https:') &&
      url.hostname.length > 0 &&
      // Check for valid hostname format (at least one dot, valid chars)
      /^[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(\.[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*$/.test(
        url.hostname,
      ) &&
      // At least one dot in hostname (e.g., example.com)
      url.hostname.includes('.')
    );
  } catch (e) {
    return false;
  }
};
