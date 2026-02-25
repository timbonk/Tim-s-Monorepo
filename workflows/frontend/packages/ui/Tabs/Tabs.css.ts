import { style } from '@/packages/styles/style.css';
import { tokens } from '@/packages/styles/tokens.css';

export const root = style({
  display: 'flex',
  flexDirection: 'column',
  gap: tokens.spacing.x11,
});

export const list = style({
  display: 'inline-flex',
  alignItems: 'center',
  gap: tokens.spacing.x7,
  alignSelf: 'flex-start',
});

export const defaultList = style({
  borderRadius: tokens.radius.x9,
  background: tokens.colors.gray3a,
  backdropFilter: `blur(${tokens.spacing.x6})`,
  padding: tokens.spacing.x5,
});

export const lineTrigger = style({
  whiteSpace: 'nowrap',
  userSelect: 'none',
  cursor: 'pointer',
  outline: 'none',
  position: 'relative',

  textBoxTrim: 'trim-both',
  textBoxEdge: 'cap',
  fontFamily: tokens.font.family.text,
  fontSize: tokens.font.size.x3,
  fontWeight: tokens.font.weight.medium,
  lineHeight: tokens.font.lineHeight.x2,
  letterSpacing: tokens.font.spacing.x2,
  color: tokens.colors.gray12,

  paddingY: tokens.spacing.x8,
  paddingX: tokens.spacing.x7,
  display: 'flex',
  alignItems: 'center',
  gap: tokens.spacing.x6,

  selectors: {
    '&::after': {
      content: '""',
      position: 'absolute',
      left: 0,
      right: 0,
      bottom: 0,
      height: tokens.borderWidth.x4,
      background: tokens.colors.gray12,
      transform: 'scaleX(0)',
      transformOrigin: 'center',
      opacity: tokens.opacity.x0,
      transition: 'transform 220ms ease, opacity 220ms ease',
    },
    '&[data-state="active"]::after': {
      transform: 'scaleX(1)',
      opacity: tokens.opacity.x100,
    },
  },
});

export const content = style({
  flexGrow: 1,
  flexShrink: 1,
  minHeight: 0,
  overflow: 'auto',
  padding: tokens.spacing.x5,
});
