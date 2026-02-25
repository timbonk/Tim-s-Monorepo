import { useCallback } from 'react';
import { useAtom } from 'jotai';
import { SidebarContentMode, testerSidebarStateAtom } from '@/jotai/dashboard';

export const useTesterSidebar = () => {
  const [{ mode, open }, setState] = useAtom(testerSidebarStateAtom);

  const setOpen = useCallback(
    (nextOpen: boolean) => {
      setState((current) => ({ ...current, open: nextOpen }));
    },
    [setState],
  );

  const show = useCallback(
    (nextMode: SidebarContentMode) => {
      setState({ mode: nextMode, open: true });
    },
    [setState],
  );

  const toggle = useCallback(
    (nextMode: SidebarContentMode) => {
      if (open && mode === nextMode) {
        setOpen(false);
        return;
      }
      setState({ mode: nextMode, open: true });
    },
    [mode, open, setOpen, setState],
  );

  return {
    mode,
    open,
    setOpen,
    show,
    toggle,
  };
};
