import { createVar } from '@vanilla-extract/css';

import { style } from '@/packages/styles/style.css';
import {
  Color,
  FontFamily,
  FontSize,
  FontSpacing,
  FontWeight,
  LineHeight,
} from '@/packages/styles/tokens.css';

export const txtColor = createVar('txtColor') as Color;
export const txtFontFamily = createVar('txtFontFamily') as FontFamily;
export const txtFontSize = createVar('txtFontSize') as FontSize;
export const txtFontWeight = createVar('txtFontWeight') as FontWeight;
export const txtLineHeight = createVar('txtLineHeight') as LineHeight;
export const txtLetterSpacing = createVar('txtLetterSpacing') as FontSpacing;
export const txtTransform = createVar('txtTransform');

export const text = style({
  fontFamily: txtFontFamily,
  fontSize: txtFontSize,
  fontWeight: txtFontWeight,
  lineHeight: txtLineHeight,
  letterSpacing: txtLetterSpacing,
  textTransform: txtTransform as 'none',
  color: txtColor,
});
