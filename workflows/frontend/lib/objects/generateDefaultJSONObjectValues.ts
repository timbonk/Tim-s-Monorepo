/**
 * Generates default values for a JSON schema object
 * @param schema JSON schema object or string
 * @returns Object with default values based on schema types
 */
export const generateDefaultJSONObjectValues = (schema: any) => {
  try {
    const parsed = typeof schema === 'string' ? JSON.parse(schema) : schema;
    const properties = parsed?.properties || {};

    return Object.entries(properties).reduce(
      (acc, [key, value]: [string, any]) => {
        switch (value.type) {
          case 'number':
          case 'integer':
            acc[key] = 0;
            break;
          case 'boolean':
            acc[key] = false;
            break;
          case 'array':
            acc[key] = [];
            break;
          case 'object':
            acc[key] = {};
            break;
          case 'null':
            acc[key] = null;
            break;
          case 'string':
            // Handle specific string formats
            switch (value.format) {
              case 'date':
              case 'date-time':
                acc[key] = new Date().toISOString();
                break;
              case 'email':
                acc[key] = 'user@example.com';
                break;
              case 'uri':
                acc[key] = 'https://example.com';
                break;
              default:
                acc[key] = '';
            }
            break;
          default:
            acc[key] = '';
        }
        return acc;
      },
      {} as Record<string, any>,
    );
  } catch (e) {
    return {};
  }
};
