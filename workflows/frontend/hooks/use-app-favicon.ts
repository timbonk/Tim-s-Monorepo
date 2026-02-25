type UseAppFaviconOptions = {
  enable?: boolean;
  useSvgFavicon?: boolean;
};
import { useEffect } from 'react';

export const useAppFavicon = (options: UseAppFaviconOptions) => {
  const { enable = true, useSvgFavicon = true } = options;

  useEffect(() => {
    if (!enable) return;

    const link: HTMLLinkElement =
      document.querySelector('link[rel*="icon"]') || document.createElement('link');

    // Use the new PNG logo for favicon
    link.href = '/newlogo.png';
    link.rel = 'shortcut icon';
    link.type = 'image/png';

    document.getElementsByTagName('head')[0].appendChild(link);
  }, [enable, useSvgFavicon]);
};
