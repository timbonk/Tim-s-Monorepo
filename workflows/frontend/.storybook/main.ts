import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { vanillaExtractPlugin } from '@vanilla-extract/vite-plugin';
import type { StorybookConfig } from '@storybook/react-vite';
import svgr from 'vite-plugin-svgr';

const config: StorybookConfig = {
  stories: ['../packages/**/*.stories.@(ts|tsx|mdx)'],
  addons: ['@storybook/addon-a11y', '@storybook/addon-docs'],
  staticDirs: [
    { from: '../packages/assets', to: '/assets' },
    { from: '../node_modules/geist/dist/fonts/geist-mono', to: '/fonts/geist-mono' },
  ],

  framework: {
    name: '@storybook/react-vite',
    options: {},
  },

  viteFinal: async (viteConfig) => {
    const dirname = path.dirname(fileURLToPath(import.meta.url));

    viteConfig.plugins = [
      ...(viteConfig.plugins ?? []),
      vanillaExtractPlugin(),
      svgr({ include: '**/packages/assets/**/*.svg' }),
    ];
    viteConfig.resolve = viteConfig.resolve ?? {};
    viteConfig.resolve.alias = {
      ...(viteConfig.resolve.alias ?? {}),
      '@': path.resolve(dirname, '..'),
      // next/font is Next.js compiler-only — stub it out for Storybook's Vite runtime
      'next/font/google': path.resolve(dirname, './mocks/next-font.ts'),
      'next/font/local': path.resolve(dirname, './mocks/next-font.ts'),
      'geist/font/mono': path.resolve(dirname, './mocks/geist-font.ts'),
      'geist/font/sans': path.resolve(dirname, './mocks/geist-font.ts'),
    };

    return viteConfig;
  },
};

export default config;
