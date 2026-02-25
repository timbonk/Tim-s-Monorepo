import { Agent } from '@/app/(dashboard)/agents/types';

/**
 * Generates a cURL command for making a call to an agent
 * @param agentId - The agent ID to call
 * @param selectedAgent - The selected agent object containing initialization schema
 * @returns The formatted cURL command string
 */
export const generateMakeCallCurl = (agentId: string, selectedAgent?: Agent | null): string => {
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

  return `curl --location 'https://agents.gigaml.com/voice/make-call' \\
--header 'Content-Type: application/json' \\
--header 'Authorization: Bearer <YOUR_API_KEY>' \\
--data '{
    "to_number": "<YOUR_PHONE_NUMBER>",
    "from_number": "<YOUR_AGENT_PHONE_NUMBER>",
    "agent_id": "${agentId}",
    "initialization_values": ${initValuesStr}
}'`;
};
