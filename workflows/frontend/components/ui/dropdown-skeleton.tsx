import { Skeleton } from '@/components/ui/skeleton';

export const DropdownSkeleton = () => {
  return (
    <div className="p-2 space-y-2">
      {Array.from({ length: 5 }).map((_, i) => (
        <Skeleton key={i} className="w-full h-6 bg-skeleton animate-pulse rounded-md" />
      ))}
    </div>
  );
};
