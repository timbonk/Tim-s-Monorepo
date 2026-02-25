import { style } from '@/packages/styles/style.css';
import { tokens } from '@/packages/styles/tokens.css';

export const overlay = style({
  position: 'fixed',
  inset: 0,
  zIndex: 1000,
  backgroundColor: tokens.colors.black8,
  opacity: tokens.opacity.x0,
  willChange: 'opacity',
  selectors: {
    '&[data-state="open"]': {
      opacity: tokens.opacity.x50,
    },
    '&[data-state="closed"]': {
      opacity: tokens.opacity.x0,
    },
  },
});

export const dialog = style({
  position: 'fixed',
  top: '50%',
  left: '50%',
  transform: 'translate(-50%, -50%)',

  display: 'flex',
  flexDirection: 'column',
  rowGap: tokens.spacing.x1,
  alignItems: 'stretch',
  justifyContent: 'stretch',

  zIndex: 1001,
  minWidth: `min(440px, calc(100vw - ${tokens.spacing.x19}))`,
  maxWidth: `calc(100vw - ${tokens.spacing.x19})`,
  maxHeight: `calc(100vh - ${tokens.spacing.x19})`,
  overflow: 'hidden',

  borderRadius: tokens.radius.x11,
  backgroundColor: tokens.colors.gray1,
  boxShadow: `0 0 0 0.75px ${tokens.colors.shadow1}, 0 12px 60px 0 ${tokens.colors.shadow3}, 0 16px 64px 0 ${tokens.colors.shadow3}, 0 16px 36px -20px ${tokens.colors.shadow4}`,
  outline: 'none',
});

export const header = style({
  position: 'relative',
  paddingY: tokens.spacing.x7,
  borderBottomWidth: tokens.borderWidth.x2,
  borderBottomStyle: 'solid',
  borderBottomColor: tokens.colors.gray4a,
});

export const title = style({
  color: tokens.colors.gray12,
  textAlign: 'center',
  fontFamily: tokens.font.family.text,
  fontSize: tokens.font.size.x5,
  fontWeight: tokens.font.weight.medium,
  lineHeight: tokens.font.lineHeight.x4,
  letterSpacing: tokens.font.spacing.x1,
});

export const headerClose = style({
  position: 'absolute',
  top: tokens.spacing.x7,
  right: tokens.spacing.x7,
  paddingX: tokens.spacing.x6,
  paddingY: tokens.spacing.x6,
});

export const content = style({
  flexGrow: 1,
  flexShrink: 1,
  minHeight: 0,
  overflow: 'auto',
  paddingX: tokens.spacing.x12,
  paddingY: tokens.spacing.x15,
  backgroundColor: tokens.colors.gray2,
});

export const footer = style({
  display: 'flex',
  flexDirection: 'row',
  columnGap: tokens.spacing.x7,
  alignItems: 'stretch',
  justifyContent: 'flex-end',
  borderTopWidth: tokens.borderWidth.x2,
  borderTopStyle: 'solid',
  borderTopColor: tokens.colors.gray4a,
  paddingY: tokens.spacing.x7,
  paddingX: tokens.spacing.x15,
});
