/** @type {import('tailwindcss').Config} */

module.exports = {
  darkMode: ['class', '[data-theme="dark"]'],
  content: [
    './app/**/*.{js,ts,jsx,tsx}',
    './components/**/*.{js,ts,jsx,tsx}',
    './context/**/*.{js,ts,jsx,tsx}',
    './packages/**/*.{js,ts,jsx,tsx}',
    './node_modules/@shadcn/ui/**/*.{js,ts,jsx,tsx}',
  ],
  safelist: [
    {
      pattern: /^((sm|md|lg|xl|2xl):)?(col|row)-span-(1|2|3|4|5|6|7|8|9|10|11|12)$/,
      variants: ['sm', 'md', 'lg', 'xl', '2xl'],
    },
  ],
  theme: {
    typography: require('./typography'),
    extend: {
      screens: {
        mobile: '100px',
        tablet: '640px',
        pc: '769px',
      },
      fontFamily: {
        mono: ['var(--font-geist-mono)'],
      },
      color: {
        DEFAULT: 'var(--color-destructive)',
      },
      borderColor: {
        DEFAULT: 'var(--color-border)',
      },
      keyframes: {
        'accordion-down': {
          from: {
            height: '0',
          },
          to: {
            height: 'var(--radix-accordion-content-height)',
          },
        },
        'accordion-up': {
          from: {
            height: 'var(--radix-accordion-content-height)',
          },
          to: {
            height: '0',
          },
        },
        'wave-slow': {
          '0%': { backgroundPosition: '200% 0' },
          '100%': { backgroundPosition: '-200% 0' },
        },
        'wave-fast': {
          '0%': { backgroundPosition: '200% 0' },
          '100%': { backgroundPosition: '-200% 0' },
        },
      },
      colors: {
        background: 'var(--color-background)',
        ['background-secondary']: 'var(--color-background-secondary)',
        ['hover']: 'var(--color-hover)',
        ['background-color']: 'var(--color-background-color)',
        primary: 'var(--color-primary)',
        ['input-secondary']: 'var(--color-input-secondary)',
        secondary: 'var(--color-secondary)',
        ['scrollbar']: 'var(--color-scrollbar)',
        brand: 'var(--color-brand)',
        destructive: 'var(--color-destructive)',
        warning: 'var(--color-warning)',
        border: 'var(--color-border)',
        input: 'var(--color-input)',
        ring: 'var(--color-ring)',
        placeholder: 'var(--color-placeholder)',
        'placeholder-strong': '#d4d4d8',
        skeleton: 'var(--color-skeleton)',
        tooltip: {
          bg: 'var(--color-tooltip-bg)',
          text: 'var(--color-tooltip-text)',
        },
        theme: {
          purple: {
            200: '#DFC0FA',
            400: '#C58CF2',
            500: '#AF66EF',
            600: '#9333EA',
          },
        },
        status: {
          success: {
            300: '#6EE7B7', // emerald-300
            400: '#34D399', // emerald-400
            500: '#10B981', // emerald-500
            800: '#065F46', // emerald-800
            950: '#052E16', // emerald-950
          },
          error: {
            300: '#FCA5A5', // red-300
            400: '#F87171', // red-400
            500: '#EF4444', // red-500
            800: '#991B1B', // red-800
            950: '#450A0A', // red-950
          },
          neutral: {
            300: '#D4D4D8', // zinc-300
            400: '#A1A1AA', // zinc-400
            500: '#71717A', // zinc-500
            800: '#27272A', // zinc-800
            950: '#09090B', // zinc-950
          },
        },
        sentiment: {
          'very-happy': '#10B981', // vibrant emerald green
          happy: '#4ADE80', // grass green (less teal)
          neutral: '#E9D758', // bright yellow-gold
          unhappy: '#F87171', // coral red
        },
        chart: {
          teal: {
            300: '#A8F7F7',
            400: '#6EE2E2',
            500: '#35CFCF',
            600: '#0FA3A3',
          },
          red: {
            300: '#FEB2B2',
            400: '#FC8181',
            500: '#F56565',
            600: '#E53E3E',
          },
          gold: {
            300: '#FDE8A9',
            400: '#F6D365',
            500: '#E8B94C',
            600: '#D69E2E',
          },
          blue: {
            300: '#A7C7FC',
            400: '#60A5FA',
            500: '#3B82F6',
            600: '#2563EB',
          },
          gray: {
            300: '#E5E7EB',
            400: '#D1D5DB',
            500: '#9CA3AF',
            600: '#6B7280',
          },
        },
        sentiment: {
          'very-happy': '#10B981', // vibrant emerald green
          happy: '#4ADE80', // grass green (less teal)
          neutral: '#E9D758', // bright yellow-gold
          unhappy: '#F87171', // coral red
        },
      },
      animation: {
        'accordion-down': 'accordion-down 0.2s ease-out',
        'accordion-up': 'accordion-up 0.2s ease-out',
        'wave-slow': 'wave-slow 7s linear infinite',
        'wave-fast': 'wave-fast 3s linear infinite',
      },
      borderRadius: {
        xl: '24px',
      },
      boxShadow: {
        'status-success': '0 0 4px rgba(16,185,129,0.15)',
        'status-error': '0 0 4px rgba(239,68,68,0.15)',
        'status-neutral': '0 0 4px rgba(113,113,122,0.15)',
      },
      fontSize: {
        xs: ['0.80rem', { lineHeight: '1rem' }],
        sm: ['0.875rem', { lineHeight: '1.25rem' }],
        base: ['0.9375rem', { lineHeight: '1.5rem' }],
        normal: ['0.9375rem', { lineHeight: '1.5rem' }],
        lg: ['1.125rem', { lineHeight: '1.75rem' }],
        xl: ['1.25rem', { lineHeight: '1.75rem' }],
        '2xl': ['1.5rem', { lineHeight: '2rem' }],
      },
    },
  },
  plugins: [
    require('@tailwindcss/typography'),
    require('tailwindcss-animate'),
    function ({ addBase }) {
      addBase({
        ':root': {
          '--theme-purple-200': '#DFC0FA',
          '--theme-purple-400': '#C58CF2',
          '--theme-purple-500': '#AF66EF',
          '--theme-purple-600': '#9333EA',
          '--theme-green-600': '#28806F',
          '--theme-teal-600': '#40C4A4',
          '--chart-teal-300': '#A8F7F7',
          '--chart-teal-400': '#6EE2E2',
          '--chart-teal-500': '#35CFCF',
          '--chart-teal-600': '#0FA3A3',
          '--chart-red-300': '#FEB2B2',
          '--chart-red-400': '#FC8181',
          '--chart-red-500': '#F56565',
          '--chart-red-600': '#E53E3E',
          '--chart-gold-300': '#FDE8A9',
          '--chart-gold-400': '#F6D365',
          '--chart-gold-500': '#E8B94C',
          '--chart-gold-600': '#D69E2E',
          '--chart-blue-300': '#A7C7FC',
          '--chart-blue-400': '#60A5FA',
          '--chart-blue-500': '#3B82F6',
          '--chart-blue-600': '#2563EB',
          '--chart-gray-300': '#E5E7EB',
          '--chart-gray-400': '#D1D5DB',
          '--chart-gray-500': '#9CA3AF',
          '--chart-gray-600': '#6B7280',
          '--theme-status-success-300': '#6EE7B7',
          '--theme-status-success-400': '#34D399',
          '--theme-status-success-500': '#10B981',
          '--theme-status-success-800': '#065F46',
          '--theme-status-success-950': '#052E16',
          '--theme-status-error-300': '#FCA5A5',
          '--theme-status-error-400': '#F87171',
          '--theme-status-error-500': '#EF4444',
          '--theme-status-error-800': '#991B1B',
          '--theme-status-error-950': '#450A0A',
          '--theme-status-neutral-300': '#CBD5E1',
          '--theme-status-neutral-400': '#94A3B8',
          '--theme-status-neutral-500': '#64748B',
          '--theme-status-neutral-800': '#1E293B',
          '--theme-status-neutral-950': '#0F172A',
          '--sentiment-very-happy': '#10B981',
          '--sentiment-happy': '#4ADE80',
          '--sentiment-neutral': '#ECD96A',
          '--sentiment-unhappy': '#F87171',
        },
        '::-webkit-scrollbar': {
          width: '6px',
        },
        '::-webkit-scrollbar-track': {
          background: 'transparent',
        },
        '::-webkit-scrollbar-thumb': {
          background: 'var(--color-scrollbar)',
          opacity: '0.5',
          borderRadius: '3px',
        },
        '*': {
          'scrollbar-width': 'thin',
          'scrollbar-color': 'var(--color-scrollbar) transparent',
        },
      });
    },
    function ({ addUtilities }) {
      const newUtilities = {
        '.overscroll-none': {
          'overscroll-behavior': 'none',
        },
      };
      addUtilities(newUtilities);
    },
  ],
};
