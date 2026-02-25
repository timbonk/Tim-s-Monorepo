import React from 'react';
import { Text, TextProps } from './Text';
import { twMerge } from 'tailwind-merge';
import PageSectionTab, { TabOption } from '@/components/navigation/tabs/PageSectionTab';

// Heading component props inherit from Text but without variant
export type HeadingProps = Omit<TextProps, 'variant'> & {
  subheader?: React.ReactNode;
  subheaderClassName?: string;
  isBorder?: boolean;
  isForm?: boolean; // New prop to add gap for forms
  isPageSectionTab?: boolean; // New prop to indicate if PageSectionTab should be rendered
  tabOptions?: TabOption[]; // Tab options for PageSectionTab
  activeTab?: string; // Active tab for PageSectionTab
  onTabChange?: (tabId: string) => void; // Tab change handler for PageSectionTab
};

// Semantic heading components for correct document structure
export const Heading1: React.FC<HeadingProps> = ({
  subheader,
  subheaderClassName,
  isBorder,
  isForm,
  isPageSectionTab,
  tabOptions,
  activeTab,
  onTabChange,
  ...props
}) => (
  <div
    className={twMerge(
      'heading-container flex flex-col',
      isBorder ? 'border-b border-b-border pb-4' : '',
      isForm ? 'gap-y-6' : '',
    )}
  >
    <Text
      {...props}
      variant="heading-1"
      removeMargin={!!subheader || !!isPageSectionTab}
      isBorder={false}
    />
    {subheader && (
      <Text variant="subheading-1" className={subheaderClassName} removeMargin isBorder={false}>
        {subheader}
      </Text>
    )}
    {isPageSectionTab && tabOptions && activeTab && onTabChange && (
      <div className="mt-4">
        <PageSectionTab tabs={tabOptions} activeTab={activeTab} onChange={onTabChange} />
      </div>
    )}
  </div>
);

export const Heading2: React.FC<HeadingProps> = ({
  subheader,
  subheaderClassName,
  isBorder,
  isForm,
  isPageSectionTab,
  tabOptions,
  activeTab,
  onTabChange,
  ...props
}) => (
  <div
    className={twMerge(
      'heading-container flex flex-col',
      isBorder ? 'border-b border-b-border pb-4' : '',
      isForm ? 'gap-y-6' : '',
    )}
  >
    <Text
      {...props}
      variant="heading-2"
      removeMargin={!!subheader || !!isPageSectionTab}
      isBorder={false}
    />
    {subheader && (
      <Text variant="subheading-2" className={subheaderClassName} removeMargin isBorder={false}>
        {subheader}
      </Text>
    )}
    {isPageSectionTab && tabOptions && activeTab && onTabChange && (
      <div className="mt-4">
        <PageSectionTab tabs={tabOptions} activeTab={activeTab} onChange={onTabChange} />
      </div>
    )}
  </div>
);

export const Heading3: React.FC<HeadingProps> = ({
  subheader,
  subheaderClassName,
  isBorder,
  isForm,
  isPageSectionTab,
  tabOptions,
  activeTab,
  onTabChange,
  ...props
}) => (
  <div
    className={twMerge(
      'heading-container flex flex-col',
      isBorder ? 'border-b border-b-border pb-4' : '',
      isForm ? 'gap-y-6' : '',
    )}
  >
    <Text
      {...props}
      variant="heading-3"
      removeMargin={!!subheader || !!isPageSectionTab}
      isBorder={false}
    />
    {subheader && (
      <Text variant="subheading-3" className={subheaderClassName} removeMargin isBorder={false}>
        {subheader}
      </Text>
    )}
    {isPageSectionTab && tabOptions && activeTab && onTabChange && (
      <div className="mt-4">
        <PageSectionTab tabs={tabOptions} activeTab={activeTab} onChange={onTabChange} />
      </div>
    )}
  </div>
);

export const Heading4: React.FC<HeadingProps> = ({
  subheader,
  subheaderClassName,
  isBorder,
  isForm,
  isPageSectionTab,
  tabOptions,
  activeTab,
  onTabChange,
  ...props
}) => (
  <div
    className={twMerge(
      'heading-container flex flex-col',
      isBorder ? 'border-b border-b-border pb-4' : '',
      isForm ? 'gap-y-6' : '',
    )}
  >
    <Text
      {...props}
      variant="heading-4"
      removeMargin={!!subheader || !!isPageSectionTab}
      isBorder={false}
    />
    {subheader && (
      <Text variant="subheading-4" className={subheaderClassName} removeMargin isBorder={false}>
        {subheader}
      </Text>
    )}
    {isPageSectionTab && tabOptions && activeTab && onTabChange && (
      <div className="mt-4">
        <PageSectionTab tabs={tabOptions} activeTab={activeTab} onChange={onTabChange} />
      </div>
    )}
  </div>
);

export const Heading5: React.FC<HeadingProps> = ({
  subheader,
  subheaderClassName,
  isBorder,
  isForm,
  isPageSectionTab,
  tabOptions,
  activeTab,
  onTabChange,
  ...props
}) => (
  <div
    className={twMerge(
      'heading-container flex flex-col',
      isBorder ? 'border-b border-b-border pb-4' : '',
      isForm ? 'gap-y-6' : '',
    )}
  >
    <Text
      {...props}
      variant="heading-5"
      removeMargin={!!subheader || !!isPageSectionTab}
      isBorder={false}
    />
    {subheader && (
      <Text variant="subheading-5" className={subheaderClassName} removeMargin isBorder={false}>
        {subheader}
      </Text>
    )}
    {isPageSectionTab && tabOptions && activeTab && onTabChange && (
      <div className="my-4">
        <PageSectionTab tabs={tabOptions} activeTab={activeTab} onChange={onTabChange} />
      </div>
    )}
  </div>
);

export const Heading6: React.FC<HeadingProps> = ({
  subheader,
  subheaderClassName,
  isBorder,
  isForm,
  isPageSectionTab,
  tabOptions,
  activeTab,
  onTabChange,
  ...props
}) => (
  <div
    className={twMerge(
      'heading-container flex flex-col',
      isBorder ? 'border-b border-b-border pb-4' : '',
      isForm ? 'gap-y-6' : '',
    )}
  >
    <Text
      {...props}
      variant="heading-6"
      removeMargin={!!subheader || !!isPageSectionTab}
      isBorder={false}
    />
    {subheader && (
      <Text variant="subheading-6" className={subheaderClassName} removeMargin isBorder={false}>
        {subheader}
      </Text>
    )}
    {isPageSectionTab && tabOptions && activeTab && onTabChange && (
      <div className="mt-4">
        <PageSectionTab tabs={tabOptions} activeTab={activeTab} onChange={onTabChange} />
      </div>
    )}
  </div>
);
