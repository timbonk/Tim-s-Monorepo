'use client';

import { isSidebarShrunkAtom } from '@/jotai/navigation';
import { useAtomValue } from 'jotai';
import { ReactNode } from 'react';

interface PageContainerProps {
  children: ReactNode;
  gradientClass?: string;
}

const PageContainer = ({ children, gradientClass }: PageContainerProps) => {
  const isSidebarShrunk = useAtomValue(isSidebarShrunkAtom);
  const maxWidth = `calc(100vw - ${isSidebarShrunk ? '52px' : '240px'})`;

  return (
    <div className="bg-background-secondary min-h-screen relative md:w-full" style={{ maxWidth }}>
      <div
        style={{
          background: gradientClass,
          maxWidth,
        }}
        className="h-[260px] absolute w-full top-0 left-0 pointer-events-none"
      />

      <div className={`flex-1 px-6 py-4 bg-background min-h-screen`}>{children}</div>
    </div>
  );
};

export default PageContainer;
