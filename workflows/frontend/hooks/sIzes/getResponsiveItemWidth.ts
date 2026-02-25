import { useState, useEffect, useRef } from 'react';
import debounce from 'lodash/debounce';

/**
 * Hook to measure and track an element's width with debouncing
 * @param debounceMs Debounce time in milliseconds
 * @returns Object containing ref to attach to element, measured width, and a function to force update
 */
export const useResponsiveWidth = (debounceMs = 100) => {
  const [width, setWidth] = useState(0);
  const elementRef = useRef<HTMLElement | null>(null);

  const updateWidth = () => {
    if (elementRef.current) {
      setWidth(elementRef.current.offsetWidth);
    }
  };

  // Create debounced update function
  const debouncedUpdateWidth = useRef(
    debounce(() => {
      updateWidth();
    }, debounceMs),
  ).current;

  // Set up resize observer with debouncing
  useEffect(() => {
    // Initial measurement
    updateWidth();

    // Set up resize observer
    const resizeObserver = new ResizeObserver(() => {
      debouncedUpdateWidth();
    });

    if (elementRef.current) {
      resizeObserver.observe(elementRef.current);
    }

    // Handle window resize as well
    window.addEventListener('resize', debouncedUpdateWidth);

    // Cleanup
    return () => {
      resizeObserver.disconnect();
      window.removeEventListener('resize', debouncedUpdateWidth);
      debouncedUpdateWidth.cancel();
    };
  }, [debouncedUpdateWidth]);

  // Function to set the ref and immediately measure
  const setRef = (element: HTMLElement | null) => {
    elementRef.current = element;
    if (element) {
      updateWidth();
    }
  };

  // Function to force an update
  const forceUpdate = () => {
    updateWidth();
  };

  return { ref: setRef, width, forceUpdate };
};
