import {
  ACTIONS_API_ROUTE,
  AGENTS_API_ROUTE,
  KNOWLEDGE_PAGE_ROUTE,
  MOBILE_NUMBERS_API_ROUTE,
  STATS_API_ROUTE,
  EXTERNAL_API_ROUTE,
} from '@/constants/apis.ts/internal-routes/routes';
import { AppType } from '@/types/dashboard';
import { useEffect, useState } from 'react';

export const getTypeFromPathname = (pathname: string): AppType => {
  if (pathname === `/${STATS_API_ROUTE}`) return 'Dashboard';
  if (pathname === `/${MOBILE_NUMBERS_API_ROUTE}`) return 'Voice';
  if (pathname === `/${ACTIONS_API_ROUTE}`) return 'APIs';
  if (pathname === `/${AGENTS_API_ROUTE}`) return 'Agents';
  if (pathname === `/${KNOWLEDGE_PAGE_ROUTE}`) return 'KnowledgeBase';
  if (pathname.startsWith(`/${EXTERNAL_API_ROUTE}`)) return 'Integrations';
  if (pathname.startsWith('/secrets')) return 'Secrets';

  // Default case - capitalize first letter
  const type = pathname.slice(1);
  return (type.charAt(0).toUpperCase() + type.slice(1)) as AppType;
};

export const timeAgo = (timestampMs: number | string): string => {
  // console.log("timestampMs", typeof timestampMs, timestampMs);
  const timestamp = typeof timestampMs === 'string' ? new Date(timestampMs).getTime() : timestampMs;
  const seconds = Math.floor(Date.now() - timestamp);

  // Define time intervals in milliseconds
  const intervals = {
    year: 31536000000,
    month: 2592000000,
    week: 604800000,
    day: 86400000,
    hr: 3600000,
    min: 60000,
    sec: 1000,
  };

  // Handle future dates
  if (seconds < 0) {
    return 'in the future';
  }

  // Handle just now
  if (seconds < 10000) {
    return 'just now';
  }

  // Find the appropriate interval
  for (const [unit, msInUnit] of Object.entries(intervals)) {
    const interval = Math.floor(seconds / msInUnit);
    if (interval >= 1) {
      return interval === 1 ? `1 ${unit} ago` : `${interval} ${unit}s ago`;
    }
  }

  return 'just now';
};

export const formatDuration = (totalSeconds: number): string => {
  // Round in case of decimals
  totalSeconds = Math.round(totalSeconds);

  if (totalSeconds < 0) return '0s';

  const weeks = Math.floor(totalSeconds / (3600 * 24 * 7));
  const days = Math.floor((totalSeconds % (3600 * 24 * 7)) / (3600 * 24));
  const hours = Math.floor((totalSeconds % (3600 * 24)) / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;

  const parts = [];
  if (weeks > 0) parts.push(`${weeks}w`);
  if (days > 0) parts.push(`${days}d`);
  if (hours > 0) parts.push(`${hours}hr`);
  if (minutes > 0) parts.push(`${minutes}m`);
  if (seconds > 0 || parts.length === 0) parts.push(`${seconds}s`);

  return parts.join(' ');
};

export const formatList = (list: string[] | number[]): string => {
  if (!list?.length) return '-';
  return list.join(', ');
};

export const formatTableDate = (timestampMs: number): string => {
  const date = new Date(timestampMs);
  const now = new Date();
  const diffMs = now.getTime() - timestampMs;
  const hourInMs = 3600000;
  const dayInMs = 86400000;

  // If time is less than 1 hour, return hr:min am/pm (Ex. 01:00 AM)
  if (diffMs < hourInMs) {
    return date.toLocaleTimeString('en-US', {
      hour: '2-digit',
      minute: '2-digit',
      hour12: true,
    });
  }

  // If time is less than 1 day, return hr:min am/pm
  if (diffMs < dayInMs) {
    return date.toLocaleTimeString('en-US', {
      hour: '2-digit',
      minute: '2-digit',
      hour12: true,
    });
  }

  // If time is less than 1 month or more, return day/month/year short format
  return date.toLocaleDateString('en-US', {
    month: '2-digit',
    day: '2-digit',
    year: '2-digit',
  });
};

export const useDebouncedValue = <T>(value: T, delay: number): T => {
  const [debouncedValue, setDebouncedValue] = useState<T>(value);

  useEffect(() => {
    const handler = setTimeout(() => {
      setDebouncedValue(value);
    }, delay);

    return () => {
      clearTimeout(handler);
    };
  }, [value, delay]);

  return debouncedValue;
};

// Normalize a freeform search query for consistent filtering
export const normalizeSearchQuery = (query: string | null | undefined): string => {
  return (query ?? '').trim().toLowerCase();
};

// Generic helper to filter a list of objects by text keys
export const filterByTextFields = <T extends Record<string, any>>(
  items: T[],
  query: string,
  keys: (keyof T)[],
): T[] => {
  const q = normalizeSearchQuery(query);
  if (!q) return items;
  return items.filter((item) =>
    keys.some((k) =>
      String(item[k] ?? '')
        .toLowerCase()
        .includes(q),
    ),
  );
};
