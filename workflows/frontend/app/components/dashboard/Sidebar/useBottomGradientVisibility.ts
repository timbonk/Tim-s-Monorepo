import { useEffect, useRef, useState } from 'react';

export const useBottomGradientVisibility = () => {
  const navScrollRef = useRef<HTMLDivElement | null>(null);
  const [showBottomGradient, setShowBottomGradient] = useState(false);

  useEffect(() => {
    const updateBottomGradientVisibility = () => {
      const el = navScrollRef.current;
      if (!el) return;

      const canScroll = el.scrollHeight - el.clientHeight > 1;
      const isAtBottom = el.scrollTop + el.clientHeight >= el.scrollHeight - 1;
      setShowBottomGradient(canScroll && !isAtBottom);
    };

    const element = navScrollRef.current;
    if (!element) return;

    const id = requestAnimationFrame(updateBottomGradientVisibility);
    element.addEventListener('scroll', updateBottomGradientVisibility, { passive: true });
    window.addEventListener('resize', updateBottomGradientVisibility);

    const resizeObserver =
      typeof ResizeObserver !== 'undefined'
        ? new ResizeObserver(updateBottomGradientVisibility)
        : null;

    resizeObserver?.observe(element);
    if (element.firstElementChild instanceof HTMLElement) {
      resizeObserver?.observe(element.firstElementChild);
    }

    return () => {
      cancelAnimationFrame(id);
      element.removeEventListener('scroll', updateBottomGradientVisibility);
      window.removeEventListener('resize', updateBottomGradientVisibility);
      resizeObserver?.disconnect();
    };
  }, []);

  return { navScrollRef, showBottomGradient };
};
