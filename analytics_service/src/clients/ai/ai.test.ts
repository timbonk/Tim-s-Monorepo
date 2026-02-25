import { describe, it, expect, vi, beforeEach } from 'vitest';
import { z } from 'zod';

const IS_LIVE = process.env.LIVE_CLIENT_TESTS === 'true';

// -- Mocked suite --

describe.skipIf(IS_LIVE)('AI client (mocked)', () => {
  const mockGenerateText = vi.fn();
  const mockOutputObject = vi.fn();

  beforeEach(() => {
    vi.resetModules();
    vi.resetAllMocks();

    process.env.AWS_REGION = 'us-east-1';

    vi.doMock('src/clients/vault/index.js', () => ({
      getSecret: vi.fn().mockResolvedValue('test-api-key'),
      getSecrets: vi.fn().mockResolvedValue({
        AZURE_API_KEY: 'test-key',
        AZURE_API_BASE: 'https://test-resource.cognitiveservices.azure.com/',
      }),
    }));

    vi.doMock('src/logger.js', () => ({
      logger: { info: vi.fn(), warn: vi.fn(), error: vi.fn() },
    }));

    mockOutputObject.mockReturnValue({ type: 'object' });

    vi.doMock('ai', () => ({
      generateText: mockGenerateText,
      Output: { object: mockOutputObject },
    }));

    const mockProviderFactory = () =>
      vi.fn().mockReturnValue(vi.fn().mockReturnValue({ modelId: 'mock' }));

    vi.doMock('@ai-sdk/anthropic', () => ({ createAnthropic: mockProviderFactory() }));
    vi.doMock('@ai-sdk/openai', () => ({ createOpenAI: mockProviderFactory() }));
    vi.doMock('@ai-sdk/google', () => ({ createGoogleGenerativeAI: mockProviderFactory() }));
    vi.doMock('@ai-sdk/azure', () => ({ createAzure: mockProviderFactory() }));
    vi.doMock('@ai-sdk/amazon-bedrock', () => ({ createAmazonBedrock: mockProviderFactory() }));
    vi.doMock('@ai-sdk/cohere', () => ({ createCohere: mockProviderFactory() }));
  });

  // -- generateText --

  it('generates text from prompt', async () => {
    mockGenerateText.mockResolvedValueOnce({
      text: 'Hello, world!',
      usage: { inputTokens: 5, outputTokens: 3 },
    });

    const { generateText } = await import('./index.js');
    const result = await generateText({
      model: 'anthropic:claude-sonnet-4-6',
      prompt: 'Say hello',
    });

    expect(result.text).toBe('Hello, world!');
    expect(result.usage.inputTokens).toBe(5);
    expect(result.usage.outputTokens).toBe(3);
  });

  it('generateText passes optional params', async () => {
    mockGenerateText.mockResolvedValueOnce({
      text: 'ok',
      usage: { inputTokens: 5, outputTokens: 1 },
    });

    const { generateText } = await import('./index.js');
    await generateText({
      model: 'openai:gpt-4o',
      prompt: 'test',
      system: 'Be concise.',
      maxTokens: 500,
      temperature: 0.7,
    });

    expect(mockGenerateText).toHaveBeenCalledWith(
      expect.objectContaining({
        system: 'Be concise.',
        maxOutputTokens: 500,
        temperature: 0.7,
      }),
    );
  });

  // -- generateObject --

  it('generates object from schema', async () => {
    const schema = z.object({ name: z.string(), age: z.number() });
    const expectedOutput = { name: 'Alice', age: 30 };

    mockGenerateText.mockResolvedValueOnce({
      output: expectedOutput,
      usage: { inputTokens: 10, outputTokens: 20 },
    });

    const { generateObject } = await import('./index.js');
    const result = await generateObject({
      model: 'anthropic:claude-sonnet-4-6',
      schema,
      prompt: 'Generate a test user',
    });

    expect(result.object).toEqual(expectedOutput);
    expect(result.usage.inputTokens).toBe(10);
    expect(result.usage.outputTokens).toBe(20);
  });

  it('generateObject passes optional params', async () => {
    mockGenerateText.mockResolvedValueOnce({
      output: { x: 'ok' },
      usage: { inputTokens: 10, outputTokens: 5 },
    });

    const { generateObject } = await import('./index.js');
    await generateObject({
      model: 'anthropic:claude-sonnet-4-6',
      schema: z.object({ x: z.string() }),
      prompt: 'test',
      system: 'You are helpful.',
      maxTokens: 1000,
      temperature: 0.5,
    });

    expect(mockGenerateText).toHaveBeenCalledWith(
      expect.objectContaining({
        system: 'You are helpful.',
        maxOutputTokens: 1000,
        temperature: 0.5,
      }),
    );
  });

  it('throws when output is null', async () => {
    mockGenerateText.mockResolvedValueOnce({
      output: null,
      usage: { inputTokens: 5, outputTokens: 0 },
    });

    const { generateObject } = await import('./index.js');
    await expect(
      generateObject({
        model: 'anthropic:claude-sonnet-4-6',
        schema: z.object({ x: z.string() }),
        prompt: 'test',
      }),
    ).rejects.toThrow('AI model did not generate a valid object');
  });

  // -- Error cases --

  it('throws on invalid model format (no colon)', async () => {
    const { generateObject } = await import('./index.js');
    await expect(
      generateObject({
        model: 'no-colon-here',
        schema: z.object({ x: z.string() }),
        prompt: 'test',
      }),
    ).rejects.toThrow(/expected format "provider:model-id"/);
  });

  it('throws on unknown provider', async () => {
    const { generateObject } = await import('./index.js');
    await expect(
      generateObject({
        model: 'badprovider:some-model',
        schema: z.object({ x: z.string() }),
        prompt: 'test',
      }),
    ).rejects.toThrow(/Unknown AI provider "badprovider"/);
  });

  // -- Provider resolution --

  const providers = ['anthropic', 'openai', 'google', 'azure', 'bedrock', 'cohere'];

  for (const provider of providers) {
    it(`resolves ${provider} provider`, async () => {
      mockGenerateText.mockResolvedValueOnce({
        text: 'ok',
        usage: { inputTokens: 1, outputTokens: 1 },
      });

      const { generateText } = await import('./index.js');
      const result = await generateText({
        model: `${provider}:some-model`,
        prompt: 'test',
      });

      expect(result.text).toBe('ok');
    });
  }
});

// -- Live suite --

describe.runIf(IS_LIVE)('AI client (live)', () => {
  const PROMPT = 'Reply with exactly the word "hello" and nothing else.';
  const OBJECT_SCHEMA = z.object({
    name: z.string(),
    capital: z.string(),
    population: z.number(),
  });
  const OBJECT_PROMPT = 'Give me information about France.';

  const assertTextResult = (result: {
    text: string;
    usage: { inputTokens: number | undefined; outputTokens: number | undefined };
  }) => {
    expect(result.text.toLowerCase()).toContain('hello');
    expect(result.usage.inputTokens).toBeGreaterThan(0);
    expect(result.usage.outputTokens).toBeGreaterThan(0);
  };

  const assertObjectResult = (result: {
    object: { name: string; capital: string; population: number };
    usage: { inputTokens: number | undefined };
  }) => {
    expect(result.object.name).toBe('France');
    expect(result.object.capital).toBe('Paris');
    expect(typeof result.object.population).toBe('number');
    expect(result.usage.inputTokens).toBeGreaterThan(0);
  };

  // -- generateText per provider --

  it('generateText — anthropic', { timeout: 30_000 }, async () => {
    const { generateText } = await import('./index.js');
    assertTextResult(
      await generateText({
        model: 'anthropic:claude-sonnet-4-6',
        prompt: PROMPT,
        temperature: 0,
      }),
    );
  });

  it('generateText — openai', { timeout: 30_000 }, async () => {
    const { generateText } = await import('./index.js');
    assertTextResult(
      await generateText({ model: 'openai:gpt-4o-mini', prompt: PROMPT, temperature: 0 }),
    );
  });

  it('generateText — google', { timeout: 30_000 }, async () => {
    const { generateText } = await import('./index.js');
    assertTextResult(
      await generateText({ model: 'google:gemini-2.0-flash', prompt: PROMPT, temperature: 0 }),
    );
  });

  it('generateText — azure', { timeout: 30_000 }, async () => {
    const { generateText } = await import('./index.js');
    assertTextResult(
      await generateText({ model: 'azure:gpt-4o-mini', prompt: PROMPT, temperature: 0 }),
    );
  });

  it('generateText — bedrock', { timeout: 30_000 }, async () => {
    const { generateText } = await import('./index.js');
    assertTextResult(
      await generateText({
        model: 'bedrock:us.anthropic.claude-sonnet-4-6',
        prompt: PROMPT,
        temperature: 0,
      }),
    );
  });

  it('generateText — cohere', { timeout: 30_000 }, async () => {
    const { generateText } = await import('./index.js');
    assertTextResult(
      await generateText({ model: 'cohere:command-r7b-12-2024', prompt: PROMPT, temperature: 0 }),
    );
  });

  // -- generateObject per provider --

  it('generateObject — anthropic', { timeout: 30_000 }, async () => {
    const { generateObject } = await import('./index.js');
    assertObjectResult(
      await generateObject({
        model: 'anthropic:claude-sonnet-4-6',
        schema: OBJECT_SCHEMA,
        prompt: OBJECT_PROMPT,
        temperature: 0,
      }),
    );
  });

  it('generateObject — openai', { timeout: 30_000 }, async () => {
    const { generateObject } = await import('./index.js');
    assertObjectResult(
      await generateObject({
        model: 'openai:gpt-4o-mini',
        schema: OBJECT_SCHEMA,
        prompt: OBJECT_PROMPT,
        temperature: 0,
      }),
    );
  });

  it('generateObject — google', { timeout: 30_000 }, async () => {
    const { generateObject } = await import('./index.js');
    assertObjectResult(
      await generateObject({
        model: 'google:gemini-2.0-flash',
        schema: OBJECT_SCHEMA,
        prompt: OBJECT_PROMPT,
        temperature: 0,
      }),
    );
  });

  it('generateObject — azure', { timeout: 30_000 }, async () => {
    const { generateObject } = await import('./index.js');
    assertObjectResult(
      await generateObject({
        model: 'azure:gpt-4o-mini',
        schema: OBJECT_SCHEMA,
        prompt: OBJECT_PROMPT,
        temperature: 0,
      }),
    );
  });

  it('generateObject — bedrock', { timeout: 30_000 }, async () => {
    const { generateObject } = await import('./index.js');
    assertObjectResult(
      await generateObject({
        model: 'bedrock:us.anthropic.claude-sonnet-4-6',
        schema: OBJECT_SCHEMA,
        prompt: OBJECT_PROMPT,
        temperature: 0,
      }),
    );
  });

  it('generateObject — cohere', { timeout: 30_000 }, async () => {
    const { generateObject } = await import('./index.js');
    assertObjectResult(
      await generateObject({
        model: 'cohere:command-r7b-12-2024',
        schema: OBJECT_SCHEMA,
        prompt: OBJECT_PROMPT,
        temperature: 0,
      }),
    );
  });
});
