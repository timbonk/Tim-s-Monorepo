import React from 'react';
import { Text } from '@/components/typography/brand';

const ErrorMessageText: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <Text variant="error">{children}</Text>
);

export default ErrorMessageText;
