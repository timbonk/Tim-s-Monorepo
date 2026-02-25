import { tokens } from '@/packages/styles/tokens.css';

import {
  tooltipFontSize,
  tooltipLetterSpacing,
  tooltipLineHeight,
  tooltipPaddingLeft,
  tooltipPaddingRight,
  tooltipPaddingY,
} from './Tooltip.css';

export const tooltipTokens = {
  default: {
    [tooltipPaddingY]: tokens.spacing.x7,
    [tooltipPaddingLeft]: tokens.spacing.x9,
    [tooltipPaddingRight]: tokens.spacing.x11,
    [tooltipFontSize]: tokens.font.size.x3,
    [tooltipLineHeight]: tokens.font.lineHeight.x3,
    [tooltipLetterSpacing]: tokens.font.spacing.x3,
  },
  small: {
    [tooltipPaddingY]: tokens.spacing.x6,
    [tooltipPaddingLeft]: tokens.spacing.x7,
    [tooltipPaddingRight]: tokens.spacing.x7,
    [tooltipFontSize]: tokens.font.size.x2,
    [tooltipLineHeight]: tokens.font.lineHeight.x2,
    [tooltipLetterSpacing]: tokens.font.spacing.x2,
  },
};
