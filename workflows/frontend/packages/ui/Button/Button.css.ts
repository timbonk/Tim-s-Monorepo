import { createVar } from '@vanilla-extract/css';

import { style } from '@/packages/styles/style.css';
import {
  Color,
  FontSize,
  FontSpacing,
  FontWeight,
  LineHeight,
  Opacity,
  Radius,
  Space,
  tokens,
} from '@/packages/styles/tokens.css';

export const btnText = createVar('btnText') as Color;
export const btnTextHover = createVar('btnTextHover') as Color;
export const btnBg = createVar('btnBg');
export const btnBgHover = createVar('btnBgHover');
export const btnBgActive = createVar('btnBgActive');
export const btnFontSize = createVar('btnFontSize') as FontSize;
export const btnFontWeight = createVar('btnFontWeight') as FontWeight;
export const btnLineHeight = createVar('btnLineHeight') as LineHeight;
export const btnPaddingX = createVar('btnPaddingX') as Space;
export const btnPaddingY = createVar('btnPaddingY') as Space;
export const btnOpacity = createVar('btnOpacity') as Opacity;
export const btnRadius = createVar('btnRadius') as Radius;
export const btnIconSize = createVar('btnIconSize') as Space;
export const btnLetterSpacing = createVar('btnLetterSpacing') as FontSpacing;
export const btnGap = createVar('btnGap') as Space;
export const btnBoxShadow = createVar('btnBoxShadow');
export const btnHoverBoxShadow = createVar('btnHoverBoxShadow');
export const btnActiveBoxShadow = createVar('btnActiveBoxShadow');

export const button = style({
  whiteSpace: 'nowrap',
  userSelect: 'none',
  cursor: 'pointer',
  outline: 'none',

  display: 'inline-flex',
  alignItems: 'center',
  justifyContent: 'center',
  gap: btnGap,

  paddingX: btnPaddingX,
  paddingY: btnPaddingY,

  border: 'none',
  borderRadius: btnRadius,

  fontFamily: tokens.font.family.text,
  fontSize: btnFontSize,
  fontWeight: btnFontWeight,
  lineHeight: btnLineHeight,
  letterSpacing: btnLetterSpacing,

  color: btnText,
  background: btnBg,
  opacity: btnOpacity,
  boxShadow: btnBoxShadow,
  textBoxTrim: 'trim-both',
  textBoxEdge: 'cap',
  transition: 'background 140ms ease, color 140ms ease, box-shadow 140ms ease',

  selectors: {
    '&:hover': {
      outline: 'none',
      color: btnTextHover,
      background: btnBgHover,
      boxShadow: btnHoverBoxShadow,
    },
    '&:active': {
      outline: 'none',
      background: btnBgActive,
      boxShadow: btnActiveBoxShadow,
    },
    '&:focus-visible': {
      outline: 'none',
    },
    '&[data-disabled="true"]': {
      cursor: 'default',
      outline: 'none',
    },
  },
});

export const icon = style({
  width: btnIconSize,
  height: btnIconSize,
  color: btnText,
});
