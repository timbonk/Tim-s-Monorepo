/**
 * Checks if a string is in snake_case format and valid as a Python identifier.
 * @param str String to check
 * @returns boolean indicating if string is valid snake_case
 */
export const isSnakeCase = (str: string): boolean => {
  // Must start with a letter (or underscore + letter) to be a valid Python identifier.
  // Cannot start with a digit. Allows lowercase letters, digits, and underscores.
  const snakeCaseRegex = /^_?[a-z][a-z0-9]*(?:_[a-z0-9]+)*$/;
  return snakeCaseRegex.test(str);
};
