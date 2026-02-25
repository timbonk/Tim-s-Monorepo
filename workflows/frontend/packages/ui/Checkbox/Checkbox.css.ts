import { style } from '@/packages/styles/style.css';
import { tokens } from '@/packages/styles/tokens.css';

export const checkIcon = style({
  display: 'none',
  selectors: {
    ['[data-state="checked"] &']: {
      display: 'block',
    },
  },
});

export const indeterminateMark = style({
  display: 'none',
  selectors: {
    ['[data-state="indeterminate"] &']: {
      display: 'block',
    },
  },
});

export const root = style({
  width: tokens.spacing.x10,
  height: tokens.spacing.x10,
  padding: tokens.spacing.x1,

  flexShrink: 0,
  display: 'inline-flex',
  alignItems: 'center',
  justifyContent: 'center',

  border: 'none',
  borderRadius: tokens.radius.x5,
  backgroundColor: tokens.colors.base12,
  boxShadow: `0 0 0 0.75px ${tokens.colors.shadow1}, 0 2px 3px -2px ${tokens.colors.shadow2}, 0 3px 12px -4px ${tokens.colors.shadow3}, 0 4px 16px -8px ${tokens.colors.shadow3}`,

  cursor: 'pointer',
  transition: 'background-color 120ms ease, color 120ms ease, box-shadow 120ms ease',

  outline: 'none',

  selectors: {
    '&:focus-visible': {
      outline: 'none',
      boxShadow: `0 0 0 3px ${tokens.colors.gray4}, 0 0 0 1px ${tokens.colors.gray12}, 0 2px 3px -2px ${tokens.colors.shadow2}, 0 3px 12px -4px ${tokens.colors.shadow3}, 0 4px 16px -8px ${tokens.colors.shadow3}`,
    },
    '&[data-state="checked"], &[data-state="indeterminate"]': {
      background: `linear-gradient(0deg, ${tokens.colors.gray12} 0%, ${tokens.colors.gray12} 100%), ${tokens.colors.white12}`,
    },
    '&:disabled': {
      opacity: tokens.opacity.x50,
      cursor: 'not-allowed',
    },
  },
});

export const icon = style({
  width: tokens.spacing.x8,
  height: tokens.spacing.x8,
  color: tokens.colors.gray1,
});

export const indicator = style({
  width: '100%',
  height: '100%',
  display: 'inline-flex',
  alignItems: 'center',
  justifyContent: 'center',
});
