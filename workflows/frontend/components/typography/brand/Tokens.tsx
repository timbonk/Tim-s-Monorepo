// Typography/tokens.ts - Typography design tokens

export const TYPOGRAPHY = {
  // Define element types
  elements: {
    h1: 'h1',
    h2: 'h2',
    h3: 'h3',
    h4: 'h4',
    h5: 'h5',
    h6: 'h6',
    p: 'p',
    span: 'span',
    label: 'label',
    code: 'code',
    pre: 'pre',
  },

  // Pre-defined variants that engineers must choose from
  variants: {
    // Page-level headings
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    'heading-1': {
      element: 'h1',
      classes: 'flex items-center gap-2 text-4xl font-bold tracking-tight leading-tight',
      marginBottom: '',
    },
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    'heading-2': {
      element: 'h2',
      classes: 'flex items-center gap-2 text-3xl font-semibold tracking-tight leading-tight',
      marginBottom: '',
    },
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    'heading-3': {
      element: 'h3',
      classes: 'flex items-center gap-2 text-2xl font-semibold leading-snug',
      marginBottom: '',
    },
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    'heading-4': {
      element: 'h4',
      classes: 'flex items-center gap-2 text-xl font-semibold leading-snug',
      marginBottom: '',
    },
    // ACTIVE
    'heading-5': {
      element: 'h5',
      classes: 'flex items-center gap-2 text-lg font-semibold leading-normal',
      marginBottom: '',
    },
    // ACTIVE
    'heading-6': {
      element: 'h6',
      classes: 'flex items-center gap-2 text-sm font-semibold leading-normal',
      marginBottom: '',
    },

    // ACTIVE - Subheader for headings
    'heading-subheader': {
      element: 'p',
      classes: 'text-sm font-normal text-secondary mt-1 max-w-prose',
      marginBottom: 'mb-2',
    },

    // Subheadings for each heading level
    // ACTIVE - Subheadings for each heading level
    'subheading-1': {
      element: 'p',
      classes: 'text-2xl font-normal text-secondary mt-1 max-w-prose',
      marginBottom: 'mb-2',
    },
    'subheading-2': {
      element: 'p',
      classes: 'text-xl font-normal text-secondary mt-1 max-w-prose',
      marginBottom: 'mb-2',
    },
    'subheading-3': {
      element: 'p',
      classes: 'text-lg font-normal text-secondary mt-1 max-w-prose',
      marginBottom: 'mb-2',
    },
    'subheading-4': {
      element: 'p',
      classes: 'text-base font-normal text-secondary mt-1 max-w-prose',
      marginBottom: 'mb-2',
    },
    'subheading-5': {
      element: 'p',
      classes: 'text-sm font-normal text-secondary mt-1 max-w-prose',
      marginBottom: 'mb-2',
    },
    'subheading-6': {
      element: 'p',
      classes: 'text-xs font-normal text-secondary mt-1 max-w-prose',
      marginBottom: 'mb-2',
    },

    // Body text variants
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    'body-lg': {
      element: 'p',
      classes: 'text-lg font-normal leading-relaxed font-body',
      marginBottom: '',
    },
    // ACTIVE
    body: {
      element: 'p',
      classes: 'text-normal font-normal leading-relaxed font-body',
      marginBottom: '',
    },
    // ACTIVE
    'body-sm': {
      element: 'p',
      classes: 'flex items-center text-xs font-normal leading-relaxed',
      marginBottom: '',
    },

    // UI element text
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    'ui-label': {
      element: 'label',
      classes: 'text-sm font-medium leading-none font-body text-gray-700 dark:text-gray-300',
      marginBottom: 'mb-1',
    },
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    'ui-value': {
      element: 'span',
      classes: 'text-base font-normal leading-normal font-body text-gray-900 dark:text-white',
      marginBottom: 'mb-0',
    },
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    'ui-caption': {
      element: 'span',
      classes: 'text-xs font-normal leading-normal font-body text-gray-500 dark:text-gray-400',
      marginBottom: 'mb-0',
    },

    // Special cases
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    error: {
      element: 'span',
      classes: 'text-sm font-normal leading-normal font-body text-red-600 dark:text-red-400',
      marginBottom: 'mb-0',
    },
    // INACTIVE - REMOVE COMMENT AFTER FIRST USE
    success: {
      element: 'span',
      classes: 'text-sm font-normal leading-normal font-body text-green-600 dark:text-green-400',
      marginBottom: 'mb-0',
    },
  },

  // Allowed alignment options
  alignments: {
    left: 'text-left',
    center: 'text-center',
    right: 'text-right',
  },

  // Allowed justify options
  justifications: {
    start: 'justify-start',
    end: 'justify-end',
    center: 'justify-center',
    between: 'justify-between',
    around: 'justify-around',
    evenly: 'justify-evenly',
  },

  border: {
    bottom: 'border-b border-b-border pb-4',
  },
} as const;

// Type definitions based on the typography system
export type TypographyVariant = keyof typeof TYPOGRAPHY.variants;
export type TypographyAlignment = keyof typeof TYPOGRAPHY.alignments;
export type TypographyElement = keyof typeof TYPOGRAPHY.elements;
