import React from 'react';
import { Text, TextProps } from './Text';

// UI component props inherit from Text but without variant
export type UITextProps = Omit<TextProps, 'variant'>;

// Form and UI-related text components
export const Label: React.FC<UITextProps> = (props) => <Text {...props} variant="ui-label" />;

export const Value: React.FC<UITextProps> = (props) => <Text {...props} variant="ui-value" />;

export const Caption: React.FC<UITextProps> = (props) => <Text {...props} variant="ui-caption" />;

// Status text components
export const ErrorText: React.FC<UITextProps> = (props) => <Text {...props} variant="error" />;

export const SuccessText: React.FC<UITextProps> = (props) => <Text {...props} variant="success" />;
