import { Slot } from '@radix-ui/react-slot';
import { assignInlineVars } from '@vanilla-extract/dynamic';
import React from 'react';

import { classNames } from '@/packages/styles/classNames';
import {
  Color,
  FontFamily,
  FontSize,
  FontSpacing,
  FontWeight,
  LineHeight,
  tokens,
} from '@/packages/styles/tokens.css';

import * as styles from './Text.css';
import { textVariants } from './Text.tokens';

type TextProps = {
  asChild?: boolean;
  children: React.ReactNode;
  tone?: Color;
  fontFamily?: FontFamily;
  fontSize?: FontSize;
  fontWeight?: FontWeight;
  lineHeight?: LineHeight;
  letterSpacing?: FontSpacing;
  transform?: 'none' | 'uppercase' | 'lowercase' | 'capitalize';
  className?: string;
} & (
  | { variant: 'code'; subVariant: keyof (typeof textVariants)['code'] }
  | { variant: 'text'; subVariant: keyof (typeof textVariants)['text'] }
  | { variant: 'heading'; subVariant: keyof (typeof textVariants)['heading'] }
);

const BaseText = ({
  children,
  variant,
  subVariant,
  tone = tokens.colors.gray12,
  className,
  fontFamily,
  fontSize,
  fontWeight,
  lineHeight,
  letterSpacing,
  transform,
}: TextProps) => {
  const variants = textVariants as Record<string, Record<string, Record<string, string>>>;
  const config = variants[variant][subVariant];
  const variables = assignInlineVars({
    ...config,
    [styles.txtColor]: tone || 'inherit',
    ...(fontFamily ? { [styles.txtFontFamily]: fontFamily } : {}),
    ...(fontSize ? { [styles.txtFontSize]: fontSize } : {}),
    ...(fontWeight ? { [styles.txtFontWeight]: fontWeight } : {}),
    ...(lineHeight ? { [styles.txtLineHeight]: lineHeight } : {}),
    ...(letterSpacing ? { [styles.txtLetterSpacing]: letterSpacing } : {}),
    ...(transform ? { [styles.txtTransform]: transform } : {}),
  });

  return (
    <Slot className={classNames(styles.text, className)} style={variables}>
      {children}
    </Slot>
  );
};

export const Text = ({
  variant = 'normal',
  children,
  ...props
}: Omit<TextProps, 'variant' | 'subVariant' | 'asChild'> & {
  variant?: keyof (typeof textVariants)['text'];
}) => {
  return (
    <BaseText variant={'text'} subVariant={variant} {...props}>
      <span>{children}</span>
    </BaseText>
  );
};

export const Heading = ({
  variant = 'h1',
  children,
  ...props
}: Omit<TextProps, 'variant' | 'subVariant' | 'asChild'> & {
  variant?: keyof (typeof textVariants)['heading'];
}) => {
  const Component = variant;
  return (
    <BaseText variant={'heading'} subVariant={variant} {...props}>
      <Component>{children}</Component>
    </BaseText>
  );
};

export const Code = ({
  children,
  variant = 'inline',
  ...props
}: Omit<TextProps, 'variant' | 'subVariant' | 'asChild'> & {
  variant?: keyof (typeof textVariants)['code'];
}) => {
  return (
    <BaseText variant={'code'} subVariant={variant} {...props}>
      <code>{children}</code>
    </BaseText>
  );
};
