import React, { ComponentPropsWithoutRef, ElementRef, forwardRef } from 'react';

import { classNames } from '@/packages/styles/classNames';

import { Button, ButtonProps } from '../Button';
import {
  IconChevronLeftOutline12,
  IconChevronRightOutline12,
  IconDoubleChevronLeftOutline12,
  IconDoubleChevronRightOutline12,
} from '../Icons';
import { Flex, FlexProps } from '../Layout';
import * as styles from './Pagination.css';

type PaginationNavElement = ElementRef<'nav'>;
interface PaginationNavProps extends FlexProps {}

const PaginationNav = forwardRef<PaginationNavElement, PaginationNavProps>(
  ({ className, children, ...props }, ref) => (
    <Flex asChild alignY="center" {...props}>
      <nav
        ref={ref}
        role="navigation"
        aria-label="pagination"
        className={classNames(styles.nav, className)}
        data-slot="nav"
      >
        {children}
      </nav>
    </Flex>
  ),
);
PaginationNav.displayName = 'Pagination.Nav';

type PaginationContentElement = ElementRef<'ul'>;
interface PaginationContentProps extends FlexProps {}

const PaginationContent = forwardRef<PaginationContentElement, PaginationContentProps>(
  ({ className, children, ...props }, ref) => (
    <Flex asChild alignY="center" {...props}>
      <ul ref={ref} className={className} data-slot="content">
        {children}
      </ul>
    </Flex>
  ),
);
PaginationContent.displayName = 'Pagination.Content';

type PaginationItemElement = ElementRef<'li'>;
interface PaginationItemProps extends ComponentPropsWithoutRef<'li'> {}

const PaginationItem = forwardRef<PaginationItemElement, PaginationItemProps>(
  ({ className, ...props }, ref) => (
    <li ref={ref} className={className} data-slot="item" {...props} />
  ),
);
PaginationItem.displayName = 'Pagination.Item';

type PaginationLinkProps = {
  isActive?: boolean;
} & ButtonProps;

const PaginationLink = ({
  className,
  isActive,
  variant = 'ghost',
  size = 'sm',
  ...props
}: PaginationLinkProps) => (
  <PaginationItem>
    <Button
      variant={variant}
      size={size}
      className={classNames(className)}
      data-slot="link"
      aria-current={isActive ? 'page' : undefined}
      {...props}
    />
  </PaginationItem>
);
PaginationLink.displayName = 'Pagination.Link';

const PaginationFirst = ({
  className,
  mode = 'icons',
  ...props
}: React.ComponentProps<typeof PaginationLink> & { mode?: 'icons' | 'text' }) => (
  <PaginationLink
    aria-label="Go to first page"
    className={classNames(className)}
    data-slot="first"
    tooltip="Go to first page"
    leftIcon={mode === 'icons' && <IconDoubleChevronLeftOutline12 />}
    {...props}
  >
    {mode === 'text' && <span>First</span>}
  </PaginationLink>
);
PaginationFirst.displayName = 'Pagination.First';

const PaginationPrevious = ({
  className,
  mode = 'icons',
  ...props
}: React.ComponentProps<typeof PaginationLink> & { mode?: 'icons' | 'text' }) => (
  <PaginationLink
    aria-label="Go to previous page"
    className={classNames(className)}
    data-slot="previous"
    tooltip="Go to previous page"
    leftIcon={mode === 'icons' && <IconChevronLeftOutline12 />}
    {...props}
  >
    {mode === 'text' && <span>Previous</span>}
  </PaginationLink>
);
PaginationPrevious.displayName = 'Pagination.Previous';

const PaginationNext = ({
  className,
  mode = 'icons',
  ...props
}: React.ComponentProps<typeof PaginationLink> & { mode?: 'icons' | 'text' }) => (
  <PaginationLink
    aria-label="Go to next page"
    className={classNames(className)}
    data-slot="next"
    tooltip="Go to next page"
    rightIcon={mode === 'icons' && <IconChevronRightOutline12 />}
    {...props}
  >
    {mode === 'text' && <span>Next</span>}
  </PaginationLink>
);
PaginationNext.displayName = 'Pagination.Next';

const PaginationLast = ({
  className,
  mode = 'icons',
  ...props
}: React.ComponentProps<typeof PaginationLink> & { mode?: 'icons' | 'text' }) => (
  <PaginationLink
    aria-label="Go to last page"
    className={classNames(className)}
    data-slot="last"
    tooltip="Go to last page"
    rightIcon={mode === 'icons' && <IconDoubleChevronRightOutline12 />}
    {...props}
  >
    {mode === 'text' && <span>Last</span>}
  </PaginationLink>
);
PaginationLast.displayName = 'Pagination.Last';

const Nav = PaginationNav;
const Content = PaginationContent;
const Item = PaginationItem;
const Link = PaginationLink;
const First = PaginationFirst;
const Previous = PaginationPrevious;
const Next = PaginationNext;
const Last = PaginationLast;
export { Content, First, Item, Last, Link, Nav, Next, Previous };

export type {
  PaginationContentElement as ContentElement,
  PaginationContentProps as ContentProps,
  PaginationItemElement as ItemElement,
  PaginationItemProps as ItemProps,
  PaginationLinkProps as LinkProps,
  PaginationNavElement as NavElement,
  PaginationNavProps as NavProps,
};
