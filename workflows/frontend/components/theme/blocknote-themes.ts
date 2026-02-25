import { lightDefaultTheme } from '@blocknote/mantine';

const getCSSVariable = (varName: string): string => {
  if (typeof window === 'undefined') {
    throw new Error('getCSSVariable called during SSR - BlockNote should only render client-side');
  }
  return getComputedStyle(document.documentElement).getPropertyValue(varName).trim();
};

export const getBlockNoteTheme = (_isDark?: boolean) => {
  return {
    ...lightDefaultTheme,
    colors: {
      ...lightDefaultTheme.colors,
      editor: {
        ...lightDefaultTheme.colors.editor,
        text: getCSSVariable('--color-primary'),
        background: getCSSVariable('--color-background-secondary'),
      },
      highlights: {
        green: { text: '#16a34a', background: '#dcfce7' },
        red: { text: '#dc2626', background: '#fee2e2' },
      },
    },
  };
};
