import { createAmazonBedrock } from '@ai-sdk/amazon-bedrock';
import { createAnthropic } from '@ai-sdk/anthropic';
import { createAzure } from '@ai-sdk/azure';
import { createCohere } from '@ai-sdk/cohere';
import { createGoogleGenerativeAI } from '@ai-sdk/google';
import { createOpenAI } from '@ai-sdk/openai';
import type { LanguageModelV3 } from '@ai-sdk/provider';
import * as VaultClient from 'src/clients/vault/index.js';

// -- Provider types --

type ProviderFn = (modelId: string) => LanguageModelV3;

// -- Lazy singletons --

let anthropicProvider: ProviderFn | null = null;

const getAnthropicProvider = async (): Promise<ProviderFn> => {
  if (anthropicProvider == null) {
    const apiKey = await VaultClient.getSecret('ANTHROPIC_API_KEY');
    anthropicProvider = createAnthropic({ apiKey });
  }
  return anthropicProvider;
};

let openaiProvider: ProviderFn | null = null;

const getOpenaiProvider = async (): Promise<ProviderFn> => {
  if (openaiProvider == null) {
    const apiKey = await VaultClient.getSecret('OPENAI_API_KEY');
    openaiProvider = createOpenAI({ apiKey });
  }
  return openaiProvider;
};

let googleProvider: ProviderFn | null = null;

const getGoogleProvider = async (): Promise<ProviderFn> => {
  if (googleProvider == null) {
    const apiKey = await VaultClient.getSecret('GEMINI_API_KEY');
    googleProvider = createGoogleGenerativeAI({ apiKey });
  }
  return googleProvider;
};

let azureProvider: ProviderFn | null = null;

const getAzureProvider = async (): Promise<ProviderFn> => {
  if (azureProvider == null) {
    const secrets = await VaultClient.getSecrets(['AZURE_API_KEY', 'AZURE_API_BASE'] as const);
    // AZURE_API_BASE is the full resource URL (e.g. "https://my-resource.cognitiveservices.azure.com/").
    // The SDK needs the resource name to build the v1 API URL on .openai.azure.com.
    const hostname = new URL(secrets.AZURE_API_BASE).hostname;
    const resourceName = hostname.split('.')[0];
    if (resourceName == null || resourceName.length === 0) {
      throw new Error(
        `Could not extract resource name from AZURE_API_BASE: ${secrets.AZURE_API_BASE}`,
      );
    }
    azureProvider = createAzure({
      apiKey: secrets.AZURE_API_KEY,
      resourceName,
    });
  }
  return azureProvider;
};

let bedrockProvider: ProviderFn | null = null;

const getBedrockProvider = async (): Promise<ProviderFn> => {
  if (bedrockProvider == null) {
    const region = process.env.AWS_REGION;
    if (region == null) {
      throw new Error('AWS_REGION environment variable is not set');
    }
    // Bedrock uses AWS env vars (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY)
    // for auth via the AWS SDK credential chain.
    bedrockProvider = createAmazonBedrock({ region });
  }
  return bedrockProvider;
};

let cohereProvider: ProviderFn | null = null;

const getCohereProvider = async (): Promise<ProviderFn> => {
  if (cohereProvider == null) {
    const apiKey = await VaultClient.getSecret('COHERE_API_KEY');
    cohereProvider = createCohere({ apiKey });
  }
  return cohereProvider;
};

// -- Provider registry --

const PROVIDERS: Record<string, (() => Promise<ProviderFn>) | undefined> = {
  anthropic: getAnthropicProvider,
  openai: getOpenaiProvider,
  google: getGoogleProvider,
  azure: getAzureProvider,
  bedrock: getBedrockProvider,
  cohere: getCohereProvider,
};

// -- Model resolution --

export const resolveModel = async (model: string): Promise<LanguageModelV3> => {
  const separatorIndex = model.indexOf(':');
  if (separatorIndex === -1) {
    throw new Error(
      `Invalid model identifier "${model}": expected format "provider:model-id" (e.g., "anthropic:claude-sonnet-4-6")`,
    );
  }

  const providerName = model.slice(0, separatorIndex);
  const modelId = model.slice(separatorIndex + 1);

  const getProvider = PROVIDERS[providerName];
  if (getProvider == null) {
    const supported = Object.keys(PROVIDERS).join(', ');
    throw new Error(`Unknown AI provider "${providerName}". Supported providers: ${supported}`);
  }

  const provider = await getProvider();
  return provider(modelId);
};
