import { Slot } from '@radix-ui/react-slot';
import React, { ComponentProps, forwardRef, useMemo } from 'react';

import { classNames } from '@/packages/styles/classNames';
import { StyleTokens } from '@/packages/styles/style.css';
import { Space } from '@/packages/styles/tokens.css';

export const styleKeys = [
  'padding',
  'paddingX',
  'paddingY',
  'margin',
  'marginX',
  'marginY',
  'gap',
  'width',
  'height',
] as const;

export type BoxProps = ComponentProps<'div'> &
  Pick<StyleTokens, Exclude<(typeof styleKeys)[number], 'width' | 'height'>> & {
    asChild?: boolean;
    width?: string | number;
    height?: string | number;
  };

export const Box = forwardRef<HTMLDivElement, BoxProps>(
  ({ children, className, asChild, style, ...props }, ref) => {
    const {
      paddingX,
      paddingY,
      marginX,
      marginY,
      width,
      height,
      padding,
      margin,
      gap,
      ...restProps
    } = props as Record<string, unknown>;

    const styles = useMemo(() => {
      const styles = {} as StyleTokens & { width?: string | number; height?: string | number };
      if (paddingX) {
        styles.paddingLeft = paddingX as Space;
        styles.paddingRight = paddingX as Space;
      }
      if (paddingY) {
        styles.paddingTop = paddingY as Space;
        styles.paddingBottom = paddingY as Space;
      }
      if (marginX) {
        styles.marginLeft = marginX as Space;
        styles.marginRight = marginX as Space;
      }
      if (marginY) {
        styles.marginTop = marginY as Space;
        styles.marginBottom = marginY as Space;
      }
      if (padding) {
        styles.padding = padding as Space;
      }
      if (margin) {
        styles.margin = margin as Space;
      }
      if (gap) {
        styles.gap = gap as Space;
      }
      if (width) {
        styles.width = width as string | number;
      }
      if (height) {
        styles.height = height as string | number;
      }
      return styles;
    }, [paddingX, paddingY, marginX, marginY, padding, margin, width, height, gap]);

    const Comp = asChild ? Slot : 'div';
    const inlineStyle = style ? style : {};

    return (
      <Comp
        ref={ref}
        {...restProps}
        className={classNames(className)}
        style={{ ...styles, ...inlineStyle }}
      >
        {children}
      </Comp>
    );
  },
);

Box.displayName = 'Box';
