import { Loader2 } from 'lucide-react';

export const LoadingSpinner = () => {
  return (
    <div className="flex items-center justify-center text-brand-400">
      <Loader2 className="h-8 w-8 animate-spin" />
    </div>
  );
};
