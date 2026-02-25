import React from 'react';
import { cn } from '@/lib/utils';
import { Body } from '@/components/typography/brand';

export interface TabOption {
  id: string;
  label: string;
  icon?: React.ReactNode;
}

interface PageSectionTabProps {
  tabs: TabOption[];
  activeTab: string;
  onChange: (tabId: string) => void;
  className?: string;
}

const PageSectionTab = ({ tabs, activeTab, onChange, className }: PageSectionTabProps) => {
  return (
    <div
      className={cn(
        'flex gap-8 flex-nowrap overflow-x-auto [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]',
        className,
      )}
    >
      {tabs.map((tab) => (
        <button
          key={tab.id}
          onClick={() => onChange(tab.id)}
          className={cn(
            'pb-1 border-b-2 flex items-center gap-2 whitespace-nowrap',
            activeTab === tab.id
              ? 'border-purple-600 font-medium'
              : 'border-transparent hover:text-primary text-secondary',
          )}
        >
          {tab.icon}
          <Body>{tab.label}</Body>
        </button>
      ))}
    </div>
  );
};

export default PageSectionTab;
