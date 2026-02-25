import {
  OpenAIMessage,
  ChatWithStats_ToolCallFunctionName,
  ChatWithStats_GeneratedCodeType,
} from '@/app/(dashboard)/agents/types';

export type GeneratedCodeItem = {
  id: string;
  type: ChatWithStats_GeneratedCodeType;
  code: string;
};

export const extractGeneratedCode = (message: OpenAIMessage): GeneratedCodeItem[] => {
  const generatedCodes: GeneratedCodeItem[] = [];

  if (message.role === 'assistant' && message.tool_calls) {
    message.tool_calls.forEach((toolCall) => {
      if (toolCall.function.name === ChatWithStats_ToolCallFunctionName.QUERY_TICKET_DATA) {
        try {
          const args = JSON.parse(toolCall.function.arguments);
          generatedCodes.push({
            id: toolCall.id,
            type: ChatWithStats_GeneratedCodeType.ELASTICSEARCH,
            code: JSON.stringify(args.query, null, 2),
          });
        } catch (e) {
          console.error('Failed to parse Elasticsearch query:', e);
        }
      } else if (toolCall.function.name === ChatWithStats_ToolCallFunctionName.RUN_PYTHON_CODE) {
        try {
          const args = JSON.parse(toolCall.function.arguments);
          generatedCodes.push({
            id: toolCall.id,
            type: ChatWithStats_GeneratedCodeType.PYTHON,
            code: args.code,
          });
        } catch (e) {
          console.error('Failed to parse Python code:', e);
        }
      }
    });
  }

  return generatedCodes;
};
