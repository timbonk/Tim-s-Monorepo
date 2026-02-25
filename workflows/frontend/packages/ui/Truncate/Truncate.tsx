import React, { useLayoutEffect, useRef, useState } from 'react';

import { tokens } from '@/packages/styles/tokens.css';

import { Flex, FlexItem } from '../Layout';
import { Tooltip } from '../Tooltip/Tooltip';

/**
 * Renders single-line truncated content and conditionally wraps it in a tooltip.
 *
 * Tooltip behavior:
 * - Default: show only when content is visually truncated.
 * - `showTooltip={false}`: disables truncation-based tooltip behavior.
 * - `alwaysShowTooltip={true}`: always show tooltip and skip truncation checks.
 * - If `tooltip` is provided, it is used as explicit tooltip content even when
 *   truncation-based tooltip is not active.
 *
 * Truncation is measured using `scrollWidth > clientWidth` and kept in sync with
 * element size changes via `ResizeObserver`.
 *
 * @param children - Content to render in the truncation container.
 * @param tooltip - Optional custom tooltip content. When truncation-based tooltip is
 * active, tooltip shows this plus the original `children`; otherwise this content is
 * shown as-is.
 * @param showTooltip - Enables/disables truncation-based tooltip behavior.
 * @param alwaysShowTooltip - Forces tooltip display regardless of truncation state.
 */
export const Truncate = ({
  children,
  tooltip,
  showTooltip = true,
  alwaysShowTooltip = false,
}: {
  children: React.ReactNode;
  tooltip?: React.ReactNode;
  showTooltip?: boolean;
  alwaysShowTooltip?: boolean;
}) => {
  const contentRef = useRef<HTMLDivElement>(null);
  const [isTruncated, setIsTruncated] = useState(false);

  useLayoutEffect(() => {
    if (alwaysShowTooltip || !showTooltip || !contentRef.current) {
      setIsTruncated(false);
      return;
    }

    const contentElement = contentRef.current;
    const updateTruncation = () => {
      setIsTruncated(contentElement.scrollWidth > contentElement.clientWidth);
    };

    const resizeObserver = new ResizeObserver(updateTruncation);
    resizeObserver.observe(contentElement);

    return () => resizeObserver.disconnect();
  }, [showTooltip, alwaysShowTooltip, children, isTruncated]);

  const truncatedContent = (
    <div className={'min-w-0'}>
      <div ref={contentRef} className="truncate">
        {children}
      </div>
    </div>
  );

  if (alwaysShowTooltip || (showTooltip && isTruncated)) {
    const tooltipContent = tooltip ? (
      <Flex vertical gap={tokens.spacing.x5}>
        <FlexItem>{tooltip}</FlexItem>
        <FlexItem>{children}</FlexItem>
      </Flex>
    ) : (
      children
    );

    return <Tooltip tooltip={tooltipContent}>{truncatedContent}</Tooltip>;
  }

  if (tooltip) {
    return <Tooltip tooltip={tooltip}>{truncatedContent}</Tooltip>;
  }

  return truncatedContent;
};
