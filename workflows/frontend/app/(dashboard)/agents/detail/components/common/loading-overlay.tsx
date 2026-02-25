import { Body } from '@/components/typography/brand';
import { Loader2 } from 'lucide-react';

// Loading Overlay Component
export const LoadingOverlay = ({ message }: { message: string }) => {
  return (
    <div className="fixed inset-0 bg-background/80 backdrop-blur-sm z-50 flex items-center justify-center">
      <div className="flex flex-col items-center gap-4 p-8 shadow-lg">
        <Loader2 className="h-10 w-10 text-primary animate-spin" />
        <Body>{message}</Body>
      </div>
    </div>
  );
};
