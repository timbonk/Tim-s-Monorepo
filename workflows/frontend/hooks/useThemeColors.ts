import { useMemo } from 'react';

const getCSSVariable = (varName: string): string => {
  if (typeof window === 'undefined') return '';
  return getComputedStyle(document.documentElement).getPropertyValue(varName).trim();
};

interface ThemeColors {
  primary: string;
  secondary: string;
  background: string;
  backgroundSecondary: string;
  hover: string;
  border: string;
  selected: string;
  selectedRowHighlight: string;
  selectedRowBorder: string;
  isDark: boolean;
}

/**
 * Hook to get theme colors for components that can't use CSS variables directly
 * (e.g., SVG elements, chart libraries like Recharts).
 */
export const useThemeColors = (): ThemeColors => {
  return useMemo(() => {
    return {
      primary: getCSSVariable('--color-primary') || '#171717',
      secondary: getCSSVariable('--color-secondary') || '#525252',
      background: getCSSVariable('--color-background') || '#fafafa',
      backgroundSecondary: getCSSVariable('--color-background-secondary') || '#ffffff',
      hover: getCSSVariable('--color-hover') || '#f0f0f0',
      border: getCSSVariable('--color-border') || '#e5e5e5',
      selected: '#171717',
      selectedRowHighlight: 'rgba(0, 0, 0, 0.05)',
      selectedRowBorder: 'rgba(0,0,0,0.2)',
      isDark: false,
    };
  }, []);
};

export default useThemeColors;
