// app/providers.tsx
'use client';
import posthog from 'posthog-js';
import { PostHogProvider } from 'posthog-js/react';
import { POSTHOG_API_KEY, POSTHOG_API_HOST } from '@/config';

if (typeof window !== 'undefined') {
  posthog.init(POSTHOG_API_KEY, {
    api_host: POSTHOG_API_HOST,
    person_profiles: 'identified_only',
    capture_pageview: false, // Disable automatic pageview capture, as we capture manually
  });
}

export const PHProvider = ({ children }: { children: React.ReactNode }) => {
  return <PostHogProvider client={posthog}>{children}</PostHogProvider>;
};
