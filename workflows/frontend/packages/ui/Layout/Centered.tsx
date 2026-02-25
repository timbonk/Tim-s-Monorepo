import React, { PropsWithChildren } from 'react';

import { classNames } from '@/packages/styles/classNames';

import { Flex, FlexProps } from './Flex';

export const Centered = ({ children, className, ...props }: PropsWithChildren<FlexProps>) => {
  return (
    <Flex
      {...props}
      className={classNames('h-full w-full', className)}
      alignY="center"
      align="center"
    >
      {children}
    </Flex>
  );
};
