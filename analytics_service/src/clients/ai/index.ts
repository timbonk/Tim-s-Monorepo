import { generateText as sdkGenerateText, Output } from 'ai';
import type { LanguageModelUsage } from 'ai';
import type { z } from 'zod';
import { logger } from 'src/logger.js';
import { resolveModel } from './providers.js';

// -- Interfaces --

export interface GenerateTextArgsIface {
  model: string;
  prompt: string;
  system?: string;
  maxTokens?: number;
  temperature?: number;
}

export interface GenerateTextResultIface {
  text: string;
  usage: LanguageModelUsage;
}

export interface GenerateObjectArgsIface<T> {
  model: string;
  schema: z.ZodType<T>;
  prompt: string;
  system?: string;
  maxTokens?: number;
  temperature?: number;
}

export interface GenerateObjectResultIface<T> {
  object: T;
  usage: LanguageModelUsage;
}

// -- Public API --

export const generateText = async (
  args: GenerateTextArgsIface,
): Promise<GenerateTextResultIface> => {
  const model = await resolveModel(args.model);

  logger.info({ model: args.model }, 'generating text');

  const result = await sdkGenerateText({
    model,
    prompt: args.prompt,
    ...(args.system != null && { system: args.system }),
    ...(args.maxTokens != null && { maxOutputTokens: args.maxTokens }),
    ...(args.temperature != null && { temperature: args.temperature }),
  });

  logger.info(
    {
      model: args.model,
      inputTokens: result.usage.inputTokens,
      outputTokens: result.usage.outputTokens,
    },
    'text generation complete',
  );

  return {
    text: result.text,
    usage: result.usage,
  };
};

export const generateObject = async <T>(
  args: GenerateObjectArgsIface<T>,
): Promise<GenerateObjectResultIface<T>> => {
  const model = await resolveModel(args.model);

  logger.info({ model: args.model }, 'generating structured object');

  const result = await sdkGenerateText({
    model,
    output: Output.object({ schema: args.schema }),
    prompt: args.prompt,
    ...(args.system != null && { system: args.system }),
    ...(args.maxTokens != null && { maxOutputTokens: args.maxTokens }),
    ...(args.temperature != null && { temperature: args.temperature }),
  });

  if (result.output == null) {
    throw new Error('AI model did not generate a valid object');
  }

  logger.info(
    {
      model: args.model,
      inputTokens: result.usage.inputTokens,
      outputTokens: result.usage.outputTokens,
    },
    'structured object generation complete',
  );

  return {
    object: result.output,
    usage: result.usage,
  };
};
