export const formatPhoneNumber = (number: string): string => {
  // Check if the input contains any digits
  if (!number || !/\d/.test(number)) {
    return number;
  }

  // Remove any non-digit characters first
  const cleaned = number.replace(/\D/g, '');

  // Get the length of the cleaned number
  const length = cleaned.length;

  // Always treat the last 4 digits as the line number
  const lineNumber = cleaned.slice(-4);

  // The 3 digits before that are the prefix
  const prefix = length > 4 ? cleaned.slice(-7, -4) : '';

  // The 3 digits before that are the area code
  const areaCode = length > 7 ? cleaned.slice(-10, -7) : '';

  // Any remaining digits are the country code
  const countryCode = length > 10 ? '+' + cleaned.slice(0, length - 10) : '';

  // Format based on what parts we have
  if (length <= 4) {
    return cleaned; // Just the line number
  } else if (length <= 7) {
    return `${prefix}-${lineNumber}`; // prefix-lineNumber
  } else if (length <= 10) {
    return `(${areaCode}) ${prefix}-${lineNumber}`; // (areaCode) prefix-lineNumber
  } else {
    return `${countryCode} (${areaCode}) ${prefix}-${lineNumber}`; // countryCode (areaCode) prefix-lineNumber
  }
};
