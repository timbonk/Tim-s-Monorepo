/**
 * Validates if a given URL points to a valid image by attempting to load it
 */
export const isImageUrlValid = (url: string): Promise<boolean> => {
  if (!url) return Promise.resolve(false);

  return new Promise((resolve) => {
    const img = new Image();

    img.onload = () => {
      resolve(true);
    };

    img.onerror = () => {
      resolve(false);
    };

    // Set crossOrigin to anonymous to handle CORS
    img.crossOrigin = 'anonymous';
    img.src = url;

    // Set a timeout in case the image takes too long to load
    setTimeout(() => {
      resolve(false);
    }, 3000);
  });
};

/**
 * Takes in an object and returns a new object where all keys with null values are omitted
 */
export const omitNullValues = <T>(obj: T): T => {
  // If the object is null, return undefined
  if (obj === null) {
    return undefined as any;
  }

  // If the object is an array, recursively call omitNullValues on each element
  if (Array.isArray(obj)) {
    return obj.map(omitNullValues) as any;
  }

  // If the object is an object, recursively call omitNullValues on each key-value pair
  if (typeof obj === 'object') {
    const result: any = {};
    for (const [key, value] of Object.entries(obj)) {
      // Skip properties with null values
      if (value === null) continue;

      // Recursively clean nested objects/arrays
      result[key] = omitNullValues(value);

      // If the cleaned result is undefined, skip this property
      if (result[key] === undefined) continue;
    }
    return result;
  }

  // If object is not an object, array, or null, return the object itself
  return obj;
};

import { ModelConfig, LLMOptions } from './types';

/**
 * Pluralize a word
 */
export const pluralize = (count: number, singular: string, plural?: string) => {
  return count === 1 ? singular : plural || `${singular}s`;
};

/**
 * Normalize llm_model to ModelConfig format.
 * Handles both legacy string format and new ModelConfig object format.
 */
export const normalizeModelConfig = (
  llm_model: ModelConfig | LLMOptions | undefined,
): ModelConfig | null => {
  if (!llm_model) return null;

  // If it's already a ModelConfig object
  if (typeof llm_model === 'object' && 'model' in llm_model) {
    return llm_model;
  }

  // If it's a string (old format), convert to ModelConfig
  return {
    model: llm_model as LLMOptions,
    reasoning_effort: null,
    verbosity: null,
  };
};
