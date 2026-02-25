import { globalStyle } from '@vanilla-extract/css';

import { pulse } from '@/packages/styles/keyframes.css';
import { style } from '@/packages/styles/style.css';
import { tokens } from '@/packages/styles/tokens.css';

export const tableRoot = style({
  width: '100%',
  height: '100%',
  position: 'relative',
  color: tokens.colors.gray12,
  backgroundColor: tokens.colors.gray2a,
  borderTopLeftRadius: tokens.radius.x9,
  borderTopRightRadius: tokens.radius.x9,
});

export const table = style({
  width: '100%',
  height: '100%',
  tableLayout: 'fixed',
});

export const tableBodyContainer = style({
  backgroundColor: tokens.colors.base11,
  borderTopLeftRadius: tokens.radius.x9,
  borderTopRightRadius: tokens.radius.x9,
  borderStyle: 'solid',
  borderWidth: tokens.borderWidth.x3,
  borderColor: tokens.colors.gray4a,
  overflow: 'hidden',
});

export const tableHeaderContainer = style({
  width: '100%',
  overflow: 'hidden',
  borderTopLeftRadius: tokens.radius.x9,
  borderTopRightRadius: tokens.radius.x9,
});

export const tableClickableRow = style({
  cursor: 'pointer',
  selectors: {
    '&:hover': {
      backgroundColor: tokens.colors.gray3,
    },
  },
});

export const tableCell = style({
  paddingY: tokens.spacing.x8,
  paddingX: tokens.spacing.x7,
  overflow: 'hidden',

  selectors: {
    'tbody tr &:first-child': {
      paddingLeft: tokens.spacing.x11,
    },
    'tbody tr &:last-child': {
      paddingRight: tokens.spacing.x11,
    },
    'tbody tr:not(:last-child) &': {
      borderBottomWidth: tokens.borderWidth.x3,
      borderBottomStyle: 'solid',
      borderBottomColor: tokens.colors.gray4a,
    },
  },
});

globalStyle(`${tableCell} > *`, {
  minWidth: 0,
  maxWidth: '100%',
});

globalStyle(`${tableCell} > span`, {
  overflow: 'hidden',
  whiteSpace: 'nowrap',
  textOverflow: 'ellipsis',
});

globalStyle(`${tableCell} > span:not([class])`, {
  display: 'block',
});

export const tableHeaderCell = style({
  paddingY: tokens.spacing.x5,
  paddingX: tokens.spacing.x1,

  selectors: {
    '&:first-child': {
      paddingLeft: tokens.spacing.x5,
    },
    '&:last-child': {
      paddingRight: tokens.spacing.x5,
    },
  },
});

export const tableHeaderCellContent = style({
  fontWeight: tokens.font.weight.medium,
  display: 'inline-block',
  paddingY: tokens.spacing.x6,
  paddingX: tokens.spacing.x7,
  fontSize: tokens.font.size.x3,
  lineHeight: tokens.font.lineHeight.x2,
  letterSpacing: tokens.font.spacing.x2,
  color: tokens.colors.gray11,
});

export const tableHeaderCellButton = style({
  lineHeight: tokens.font.lineHeight.x2,
  fontFamily: 'inherit',
  color: tokens.colors.gray11,
});

export const sortIcon = style({
  color: tokens.colors.gray9a,
  width: '10px',
  height: '10px',
});

export const selectionCell = style({
  paddingX: tokens.spacing.x1,

  selectors: {
    'thead &:first-child': {
      paddingLeft: tokens.spacing.x11,
    },
  },
});

export const expandCell = style({
  paddingX: tokens.spacing.x1,

  selectors: {
    'thead &:first-child': {
      paddingLeft: tokens.spacing.x11,
    },
    'thead &:not(:first-child)': {
      paddingLeft: tokens.spacing.x5,
    },
    'tbody &:not(:first-child)': {
      paddingLeft: tokens.spacing.x5,
    },
  },
});

export const expandedContent = style({
  selectors: {
    'tbody tr &&': {
      paddingX: tokens.spacing.x1,
      paddingY: tokens.spacing.x1,
    },
  },
});

export const skeleton = style({
  animationName: pulse,
  animationDuration: '2s',
  animationTimingFunction: 'cubic-bezier(0.4, 0, 0.6, 1)',
  animationIterationCount: 'infinite',
  height: tokens.spacing.x11,
  backgroundColor: tokens.colors.gray3a,
  borderRadius: tokens.radius.full,
});

export const paginationContainer = style({
  backdropFilter: 'blur(8px)',
  backgroundColor: tokens.colors.base10,
  borderLeftStyle: 'solid',
  borderLeftWidth: tokens.borderWidth.x3,
  borderLeftColor: tokens.colors.gray3a,
  borderRightStyle: 'solid',
  borderRightWidth: tokens.borderWidth.x3,
  borderRightColor: tokens.colors.gray3a,
  paddingY: tokens.spacing.x7,
  paddingX: tokens.spacing.x8,
});
