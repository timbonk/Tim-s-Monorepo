'use client';

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import React, { FC } from 'react';
import DiffViewer, { ReactDiffViewerProps } from 'react-diff-viewer-continued';

interface DifferencesViewProps {
  original: string;
  modified: string;
}

// To silence the type error
const DiffViewerComponent = DiffViewer as unknown as FC<ReactDiffViewerProps>;

export const DifferencesView = ({ original, modified }: DifferencesViewProps) => {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Differences</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="flex flex-col rounded-md border max-h-[600px] overflow-y-auto">
          <DiffViewerComponent
            oldValue={original}
            newValue={modified}
            splitView={true}
            useDarkTheme={false}
            hideLineNumbers={true}
            styles={{
              diffContainer: {
                overflowX: 'auto' as const,
                overflowY: 'hidden' as const,
                fontSize: '0.8rem',
              },
              gutter: {
                minWidth: '0px',
              },
              line: {
                wordBreak: 'break-word' as const,
                whiteSpace: 'pre-wrap' as const,
              },
            }}
          />
        </div>
      </CardContent>
    </Card>
  );
};
