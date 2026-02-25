import { debounce } from 'lodash-es';
import { RefObject, useEffect, useState } from 'react';

/**
 * Synchronizes horizontal scroll between a source element and one or more target elements.
 * When the source scrolls horizontally, all targets will scroll to match.
 *
 * @param sourceRef - The ref to the element that drives the scroll (typically the body container)
 * @param targetRefs - The ref(s) to the element(s) that should follow the scroll (typically the header)
 */
export function useTableScroll(
  sourceRef: RefObject<HTMLElement>,
  targetRefs: RefObject<HTMLElement> | RefObject<HTMLElement>[],
) {
  const [scrollbarWidth, setScrollbarWidth] = useState<number>(0);

  useEffect(() => {
    const source = sourceRef.current;
    if (!source) return;

    const calculateScrollbarWidth = () => {
      const hasVerticalScrollbar = source.scrollHeight > source.clientHeight;

      if (hasVerticalScrollbar) {
        setScrollbarWidth(source.offsetWidth - source.clientWidth);
        return;
      }

      setScrollbarWidth(0);
    };

    calculateScrollbarWidth();
    const debouncedCalculate = debounce(calculateScrollbarWidth, 150);
    const resizeObserver = new ResizeObserver(debouncedCalculate);
    resizeObserver.observe(source);

    return () => {
      debouncedCalculate.cancel();
      resizeObserver.disconnect();
    };
  }, [sourceRef]);

  useEffect(() => {
    const source = sourceRef.current;
    if (!source) return;

    // Normalize targetRefs to always be an array
    const targets = Array.isArray(targetRefs) ? targetRefs : [targetRefs];

    const handleScroll = () => {
      const scrollLeft = source.scrollLeft;

      targets.forEach((targetRef) => {
        const target = targetRef.current;
        if (target && target.scrollLeft !== scrollLeft) {
          target.scrollLeft = scrollLeft;
        }
      });
    };

    source.addEventListener('scroll', handleScroll, { passive: true });

    return () => {
      source.removeEventListener('scroll', handleScroll);
    };
  }, [sourceRef, targetRefs]);

  return scrollbarWidth;
}
