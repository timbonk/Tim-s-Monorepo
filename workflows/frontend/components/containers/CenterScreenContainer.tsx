import React, { ReactNode } from 'react';

interface CenterScreenContainerProps {
  children: ReactNode;
}

const CenterScreenContainer = ({ children }: CenterScreenContainerProps) => {
  return <div className="flex items-center justify-center min-h-screen">{children}</div>;
};

export default CenterScreenContainer;
