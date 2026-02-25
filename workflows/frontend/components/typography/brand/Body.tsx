import React from 'react';
import { Text, TextProps } from '../brand/Text';

// Body component props inherit from Text but without variant
export type BodyProps = Omit<TextProps, 'variant'>;

// Body text components for paragraphs and content
export const BodyLarge: React.FC<BodyProps> = (props) => <Text {...props} variant="body-lg" />;

export const Body: React.FC<BodyProps> = (props) => <Text {...props} variant="body" />;

export const BodySmall: React.FC<BodyProps> = (props) => <Text {...props} variant="body-sm" />;
// Special paragraph component with specific body variants
export interface ParagraphProps extends BodyProps {
  variant?: 'body-lg' | 'body' | 'body-sm';
}

export const Paragraph: React.FC<ParagraphProps> = ({ children, variant = 'body', ...rest }) => {
  return (
    <Text variant={variant} {...rest}>
      {children}
    </Text>
  );
};
