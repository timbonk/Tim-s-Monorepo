/**
 * Converts a value to a number, ensuring only integers are allowed.
 * Removes any non-numeric characters and returns 0 if the result is empty.
 * @param value - The value to convert (string or number)
 * @returns A number containing only integers, or 0 if empty
 */
export const onlyAllowIntegers = (value: string | number): number => {
  const numericValue =
    typeof value === 'string' ? value.replace(/[^0-9]/g, '') : String(value).replace(/[^0-9]/g, '');

  return numericValue === '' ? 0 : Number(numericValue);
};
