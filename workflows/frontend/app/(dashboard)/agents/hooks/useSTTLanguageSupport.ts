import { useState, useEffect, useMemo, useCallback } from 'react';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { STTLanguageSupportItem, TranscriptionService } from '../types';
import { getSTTLanguageSupport } from '../actions';

/**
 * Hook to fetch and cache STT provider support by language.
 * Returns helper functions to check provider compatibility.
 */
export const useSTTLanguageSupport = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [languageSupport, setLanguageSupport] = useState<STTLanguageSupportItem[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isLoaded, setIsLoaded] = useState(false);

  useEffect(() => {
    if (!accessToken || isLoaded) return;

    let mounted = true;

    const fetchSupport = async () => {
      setIsLoading(true);
      try {
        const data = await getSTTLanguageSupport(accessToken);
        if (mounted && data) {
          setLanguageSupport(data.languages);
          setIsLoaded(true);
        }
      } catch (error) {
        console.error('Error fetching STT language support:', error);
      } finally {
        if (mounted) {
          setIsLoading(false);
        }
      }
    };

    fetchSupport();

    return () => {
      mounted = false;
    };
  }, [accessToken, isLoaded]);

  // Build a lookup map for O(1) access
  const supportMap = useMemo(() => {
    const map = new Map<string, string[] | null>();
    languageSupport.forEach((item) => {
      map.set(item.code, item.supported_stt_providers);
    });
    return map;
  }, [languageSupport]);

  /**
   * Get supported STT providers for a language.
   * Returns null if all providers are supported.
   */
  const getSupportedProviders = useCallback(
    (languageCode: string): string[] | null => {
      return supportMap.get(languageCode) ?? null;
    },
    [supportMap],
  );

  /**
   * Check if an STT provider is supported for a language.
   */
  const isProviderSupported = useCallback(
    (languageCode: string, provider: TranscriptionService): boolean => {
      const supported = supportMap.get(languageCode);
      // If no entry, all providers are supported
      if (supported === undefined || supported === null) {
        return true;
      }
      return supported.includes(provider);
    },
    [supportMap],
  );

  /**
   * Filter a list of providers to only those supported for a language.
   */
  const filterSupportedProviders = useCallback(
    (languageCode: string, providers: TranscriptionService[]): TranscriptionService[] => {
      const supported = supportMap.get(languageCode);
      // If no entry, all providers are supported
      if (supported === undefined || supported === null) {
        return providers;
      }
      return providers.filter((p) => supported.includes(p));
    },
    [supportMap],
  );

  return {
    languageSupport,
    isLoading,
    isLoaded,
    getSupportedProviders,
    isProviderSupported,
    filterSupportedProviders,
  };
};
