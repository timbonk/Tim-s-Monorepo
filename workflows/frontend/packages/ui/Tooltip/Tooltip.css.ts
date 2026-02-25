import { createVar, keyframes } from '@vanilla-extract/css';

import { style } from '@/packages/styles/style.css';
import { FontSize, FontSpacing, LineHeight, Space, tokens } from '@/packages/styles/tokens.css';

export const tooltipPaddingY = createVar('tooltipPaddingY') as Space;
export const tooltipPaddingLeft = createVar('tooltipPaddingLeft') as Space;
export const tooltipPaddingRight = createVar('tooltipPaddingRight') as Space;
export const tooltipFontSize = createVar('tooltipFontSize') as FontSize;
export const tooltipLineHeight = createVar('tooltipLineHeight') as LineHeight;
export const tooltipLetterSpacing = createVar('tooltipLetterSpacing') as FontSpacing;

// Keyframe animations
const slideUpAndFade = keyframes({
  from: {
    opacity: 0,
    transform: 'translateY(2px)',
  },
  to: {
    opacity: 1,
    transform: 'translateY(0)',
  },
});

const slideRightAndFade = keyframes({
  from: {
    opacity: 0,
    transform: 'translateX(-2px)',
  },
  to: {
    opacity: 1,
    transform: 'translateX(0)',
  },
});

const slideDownAndFade = keyframes({
  from: {
    opacity: 0,
    transform: 'translateY(-2px)',
  },
  to: {
    opacity: 1,
    transform: 'translateY(0)',
  },
});

const slideLeftAndFade = keyframes({
  from: {
    opacity: 0,
    transform: 'translateX(2px)',
  },
  to: {
    opacity: 1,
    transform: 'translateX(0)',
  },
});

export const tooltipContent = style({
  paddingY: tooltipPaddingY,
  paddingLeft: tooltipPaddingLeft,
  paddingRight: tooltipPaddingRight,

  fontFamily: tokens.font.family.text,
  fontSize: tooltipFontSize,
  fontWeight: tokens.font.weight.medium,
  lineHeight: tooltipLineHeight,
  letterSpacing: tooltipLetterSpacing,

  color: tokens.colors.gray1,
  backgroundColor: tokens.colors.gray12,
  borderRadius: tokens.radius.x9,
  boxShadow: `0 0 0 0.75px ${tokens.colors.shadow1} inset, 0 2px 4px -2px ${tokens.colors.shadow2}, 0 4px 14px -4px ${tokens.colors.shadow3}, 0 6px 18px -8px ${tokens.colors.shadow3}`,

  userSelect: 'none',
  animationDuration: '400ms',
  animationTimingFunction: 'cubic-bezier(0.16, 1, 0.3, 1)',
  willChange: 'transform, opacity',

  selectors: {
    '&[data-state="delayed-open"][data-side="top"]': {
      animationName: slideDownAndFade,
    },
    '&[data-state="delayed-open"][data-side="right"]': {
      animationName: slideLeftAndFade,
    },
    '&[data-state="delayed-open"][data-side="bottom"]': {
      animationName: slideUpAndFade,
    },
    '&[data-state="delayed-open"][data-side="left"]': {
      animationName: slideRightAndFade,
    },
  },
});
