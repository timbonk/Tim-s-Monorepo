import React from 'react';
import { Heading4, Text } from './brand';

interface PageHeaderProps {
  title: string;
  subtitle?: string;
  headerClassName?: string;
}

const PageHeader = ({ title, subtitle, headerClassName }: PageHeaderProps) => (
  <div className="items-center">
    <Heading4 className={headerClassName}>{title}</Heading4>
    {subtitle && (
      <Text variant="heading-subheader" removeMargin>
        {subtitle}
      </Text>
    )}
  </div>
);

export default PageHeader;
