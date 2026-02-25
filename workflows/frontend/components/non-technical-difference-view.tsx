'use client';

import React, { FC } from 'react';
import DiffViewer, { ReactDiffViewerProps, DiffMethod } from 'react-diff-viewer-continued';

interface NonTechnicalDifferenceViewProps {
  original: string;
  modified: string;
  leftTitle?: string;
  rightTitle?: string;
}

// To silence the type error
const DiffViewerComponent = DiffViewer as unknown as FC<ReactDiffViewerProps>;

export const NonTechnicalDifferenceView = ({
  original,
  modified,
  leftTitle,
  rightTitle,
}: NonTechnicalDifferenceViewProps) => {
  return (
    <div className="rounded-md border">
      <DiffViewerComponent
        oldValue={original}
        newValue={modified}
        leftTitle={leftTitle}
        rightTitle={rightTitle}
        compareMethod={DiffMethod.TRIMMED_LINES}
        splitView={true}
        useDarkTheme={false}
        hideLineNumbers={true}
        showDiffOnly={true}
        disableWordDiff={true}
        extraLinesSurroundingDiff={1}
        styles={{
          diffContainer: {
            overflowX: 'auto' as const,
            overflowY: 'hidden' as const,
            fontSize: '0.8rem',
            backgroundColor: 'var(--bg-background-secondary)',
          },
          emptyLine: {
            background: 'var(--bg-background-secondary)',
          },
          gutter: {
            minWidth: '0px',
          },
          line: {
            wordBreak: 'break-word' as const,
            whiteSpace: 'pre-wrap' as const,
          },
          diffRemoved: {
            backgroundColor: 'rgba(255, 0, 0, 0.1)',
          },
          diffAdded: {
            backgroundColor: 'rgba(0, 255, 0, 0.1)',
            marginBottom: 16,
          },
          titleBlock: {
            background: 'var(--bg-background-tertiary)',
            padding: '8px 12px',
            fontSize: '0.75rem',
            fontWeight: '600',
            textTransform: 'uppercase' as const,
            letterSpacing: '0.05em',
            borderBottom: '1px solid var(--border-primary)',
          },
          codeFold: {
            display: 'none',
          },
        }}
      />
    </div>
  );
};
