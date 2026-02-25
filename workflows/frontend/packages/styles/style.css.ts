// eslint-disable-next-line no-restricted-imports
import { globalStyle as veGlobalStyle, style as veStyle, StyleRule } from '@vanilla-extract/css';

import {
  BorderWidth,
  Color,
  FontFamily,
  FontSize,
  FontSpacing,
  FontWeight,
  LineHeight,
  Opacity,
  Radius,
  Space,
} from './tokens.css';

const isDefined = (value: unknown) => value !== undefined && value !== null;

type BorderTokens = {
  border?: 0 | 'none';
  borderTop?: 0 | 'none';
  borderBottom?: 0 | 'none';
  borderLeft?: 0 | 'none';
  borderRight?: 0 | 'none';
  borderColor?: Color;
  borderWidth?: BorderWidth;
  borderRadius?: Radius;
  borderTopColor?: Color;
  borderTopWidth?: BorderWidth;
  borderBottomColor?: Color;
  borderBottomWidth?: BorderWidth;
  borderLeftColor?: Color;
  borderLeftWidth?: BorderWidth;
  borderRightColor?: Color;
  borderRightWidth?: BorderWidth;
  borderTopLeftRadius?: Radius;
  borderTopRightRadius?: Radius;
  borderBottomLeftRadius?: Radius;
  borderBottomRightRadius?: Radius;
  outline?: 0 | 'none';
  outlineColor?: Color;
  outlineWidth?: BorderWidth;
};

type SpacingTokens = {
  padding?: Space;
  paddingTop?: Space;
  paddingBottom?: Space;
  paddingLeft?: Space;
  paddingRight?: Space;
  paddingX?: Space;
  paddingY?: Space;
  margin?: Space;
  marginTop?: Space;
  marginBottom?: Space;
  marginLeft?: Space;
  marginRight?: Space;
  marginX?: Space;
  marginY?: Space;
  gap?: Space;
  rowGap?: Space;
  columnGap?: Space;
};

type FontTokens = {
  fontSize?: FontSize;
  fontWeight?: FontWeight;
  lineHeight?: LineHeight;
  fontFamily?: FontFamily | 'inherit';
  letterSpacing?: FontSpacing;
};

export type StyleTokens = BorderTokens &
  SpacingTokens &
  FontTokens & {
    color?: Color;
    backgroundColor?: Color;
    opacity?: Opacity;
  };

type SX = Omit<StyleRule, keyof StyleTokens | 'selectors'> &
  StyleTokens & {
    selectors?: Record<string, Omit<SX, 'selectors'>>;
  };

/**
 * Primary style utility for this codebase, intended to replace direct
 * vanilla-extract `style(...)` usage in app code.
 *
 * `style` accepts token-aware style props and expands shorthand spacing helpers:
 * - `paddingX` -> `paddingLeft` + `paddingRight`
 * - `paddingY` -> `paddingTop` + `paddingBottom`
 * - `marginX` -> `marginLeft` + `marginRight`
 * - `marginY` -> `marginTop` + `marginBottom`
 *
 * Explicit side values always win over shorthand values.
 *
 * @param styles - Token-friendly style object with optional nested `selectors`.
 * @returns A generated vanilla-extract class name.
 *
 * @example
 * const container = style({
 *   display: 'flex',
 *   paddingX: 12,
 *   paddingY: 8,
 *   backgroundColor: 'surface/default',
 *   selectors: {
 *     '&:hover': {
 *       backgroundColor: 'surface/hover',
 *     },
 *   },
 * });
 */

const mergePaddingAndMargin = (css: SX) => {
  if (isDefined(css.paddingLeft) || isDefined(css.paddingX)) {
    css.paddingLeft = isDefined(css.paddingLeft) ? css.paddingLeft : css.paddingX;
  }
  if (isDefined(css.paddingRight) || isDefined(css.paddingX)) {
    css.paddingRight = isDefined(css.paddingRight) ? css.paddingRight : css.paddingX;
  }
  if (isDefined(css.paddingTop) || isDefined(css.paddingY)) {
    css.paddingTop = isDefined(css.paddingTop) ? css.paddingTop : css.paddingY;
  }
  if (isDefined(css.paddingBottom) || isDefined(css.paddingY)) {
    css.paddingBottom = isDefined(css.paddingBottom) ? css.paddingBottom : css.paddingY;
  }
  delete css.paddingX;
  delete css.paddingY;

  if (isDefined(css.marginLeft) || isDefined(css.marginX)) {
    css.marginLeft = isDefined(css.marginLeft) ? css.marginLeft : css.marginX;
  }
  if (isDefined(css.marginRight) || isDefined(css.marginX)) {
    css.marginRight = isDefined(css.marginRight) ? css.marginRight : css.marginX;
  }
  if (isDefined(css.marginTop) || isDefined(css.marginY)) {
    css.marginTop = isDefined(css.marginTop) ? css.marginTop : css.marginY;
  }
  if (isDefined(css.marginBottom) || isDefined(css.marginY)) {
    css.marginBottom = isDefined(css.marginBottom) ? css.marginBottom : css.marginY;
  }
  delete css.marginX;
  delete css.marginY;

  if (css.selectors) {
    Object.entries(css.selectors).forEach(([_, styles]) => {
      mergePaddingAndMargin(styles);
    });
  }

  return css;
};

export const style = (styles: SX) => {
  mergePaddingAndMargin(styles);
  return veStyle(styles);
};

export const globalStyle = (selector: string, styles: SX) => {
  mergePaddingAndMargin(styles);
  return veGlobalStyle(selector, styles);
};
