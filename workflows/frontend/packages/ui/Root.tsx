import '@/packages/styles/global.css';

import * as TooltipPrimitive from '@radix-ui/react-tooltip';
import React from 'react';

export const UIRoot = ({ children }: { children: React.ReactNode }) => {
  return <TooltipPrimitive.Provider delayDuration={200}>{children}</TooltipPrimitive.Provider>;
};
