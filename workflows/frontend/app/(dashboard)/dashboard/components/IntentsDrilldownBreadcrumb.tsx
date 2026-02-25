import React from 'react';
import { ChevronRight, X } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useAtom } from 'jotai';
import { intentsDrilldownPathAtom, globalTicketFilterAtom } from '@/jotai/dashboard';

interface IntentsDrilldownBreadcrumbProps {
  onClearPath: () => void;
}

export const IntentsDrilldownBreadcrumb: React.FC<IntentsDrilldownBreadcrumbProps> = ({
  onClearPath,
}) => {
  const [drilldownPath, setDrilldownPath] = useAtom(intentsDrilldownPathAtom);
  const [, setGlobalFilter] = useAtom(globalTicketFilterAtom);

  const handleBreadcrumbClick = (index: number) => {
    // Guard against invalid index
    if (index < 0 || index >= drilldownPath.length) return;

    // Pop back to the clicked level and update global filters accordingly
    const newPath = drilldownPath.slice(0, index + 1);
    setDrilldownPath(newPath);
    setGlobalFilter((prev) => {
      if (newPath.length === 0) {
        const { intents, sub_intents, ...rest } = prev as any;
        return rest as typeof prev;
      }
      if (newPath.length === 1) {
        const { sub_intents, ...rest } = prev as any;
        return { ...rest, intents: [newPath[0]] } as typeof prev;
      }
      const { intents, ...rest } = prev as any;
      return {
        ...rest,
        intents: [newPath[0]],
        sub_intents: newPath.slice(1),
      } as typeof prev;
    });
  };

  if (drilldownPath?.length === 0) {
    return null;
  }

  return (
    <div className="flex items-center gap-1 text-sm">
      <span className="text-muted-foreground">Drilling into:</span>
      {drilldownPath.map((item, index) => (
        <React.Fragment key={index}>
          {index > 0 && <ChevronRight className="w-4 h-4 text-muted-foreground" />}
          <Button
            variant="ghost"
            size="sm"
            className="px-2 py-1 h-auto"
            onClick={() => handleBreadcrumbClick(index)}
          >
            {item}
          </Button>
        </React.Fragment>
      ))}
      <Button variant="ghost" size="sm" className="px-2 py-1 h-auto ml-2" onClick={onClearPath}>
        <X className="w-4 h-4" />
      </Button>
    </div>
  );
};
