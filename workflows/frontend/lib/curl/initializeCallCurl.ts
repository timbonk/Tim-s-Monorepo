import { Agent } from '@/app/(dashboard)/agents/types';

/**
 * Generates a cURL command for initializing a call with an agent
 * @param selectedAgent - The selected agent object containing initialization schema
 * @returns The formatted cURL command string
 */
export const generateInitializeCallCurl = (selectedAgent?: Agent | null): string => {
  // Get initialization values - use actual values if available, otherwise empty object
  // Exclude to_number and from_number from initialization values
  const initValues = selectedAgent?.initialization_schema?.properties
    ? Object.keys(selectedAgent.initialization_schema.properties)
        .filter((key) => key !== 'to_number' && key !== 'from_number')
        .reduce(
          (acc, key) => {
            const property = selectedAgent.initialization_schema!.properties[key];
            // Use default value if available, otherwise empty string for strings, 0 for numbers, false for booleans
            if (property.default !== undefined) {
              acc[key] = property.default;
            } else {
              // Set appropriate empty value based on type
              if (property.type === 'string') {
                acc[key] = '';
              } else if (property.type === 'number') {
                acc[key] = 0;
              } else if (property.type === 'boolean') {
                acc[key] = false;
              } else {
                acc[key] = '';
              }
            }
            return acc;
          },
          {} as Record<string, any>,
        )
    : {};

  const initValuesStr = JSON.stringify(initValues, null, 4);

  return `curl -L \\
  --request POST \\
  --url 'https://agents.gigaml.com/voice/initialize' \\
  --header 'Authorization: Bearer <YOUR_API_KEY>' \\
  --header 'Content-Type: application/json' \\
  --data '{
    "from_number": "<YOUR_AGENT_PHONE_NUMBER>",
    "initialization_values": ${initValuesStr}
  }'`;
};
