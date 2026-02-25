import type { Preview } from '@storybook/react-vite';
import React from 'react';

import { UIRoot } from '../packages/ui';
import '../app/globals.css';
import '../packages/styles/global.css.ts';

const THEME_BG: Record<string, string> = {
  light: '#ffffff',
  dark: '#111111',
};

const preview: Preview = {
  initialGlobals: {
    theme: 'light',
  },

  globalTypes: {
    theme: {
      description: 'Color theme',
      toolbar: {
        title: 'Theme',
        icon: 'circlehollow',
        items: [
          { value: 'light', icon: 'sun', title: 'Light' },
          { value: 'dark', icon: 'moon', title: 'Dark' },
        ],
        dynamicTitle: true,
      },
    },
  },

  decorators: [
    (Story, context) => {
      const theme = (context.globals.theme as string) ?? 'light';

      if (typeof document !== 'undefined') {
        document.documentElement.dataset.theme = theme;
        document.documentElement.classList.remove('light', 'dark');
        document.documentElement.classList.add(theme);
        document.documentElement.style.backgroundColor = THEME_BG[theme] ?? '#ffffff';
      }

      return React.createElement(UIRoot, null, React.createElement(Story));
    },
  ],

  parameters: {
    actions: { argTypesRegex: '^on[A-Z].*' },
    controls: {
      matchers: {
        color: /(background|color)$/i,
        date: /Date$/i,
      },
    },
    layout: 'centered',
    backgrounds: { disable: true },
  },
};

export default preview;
