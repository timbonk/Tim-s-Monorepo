import { Skeleton } from '@/components/ui/skeleton';
import { Loader2 } from 'lucide-react';

export const InsightsSkeleton = () => {
  return (
    <div className="w-full h-full">
      {/* Loading indicator */}
      <div className="flex items-center gap-2 mb-6 px-1">
        <Loader2 className="h-4 w-4 animate-spin text-slate-400" />
        <span className="text-sm text-slate-400">Loading insights...</span>
      </div>

      {/* Title and description skeleton */}
      <div className="mb-6 px-1">
        <Skeleton className="h-7 w-64 mb-2" />
        <Skeleton className="h-4 w-96 max-w-full" />
      </div>

      {/* Metric cards skeleton */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        {[...Array(4)].map((_, index) => (
          <div
            key={index}
            className="flex flex-col justify-between px-6 py-5 bg-gradient-to-t from-slate-500/10 to-transparent backdrop-blur-xl rounded-xl shadow-lg border border-slate-700/30"
          >
            <div className="flex items-start justify-between">
              <Skeleton className="h-4 w-32" />
              <Skeleton className="h-5 w-5 rounded" />
            </div>
            <div className="mt-4">
              <Skeleton className="h-9 w-20 mb-1" />
              <Skeleton className="h-3 w-24" />
            </div>
          </div>
        ))}
      </div>

      {/* Chart skeleton */}
      <div className="w-full">
        {/* Chart area */}
        <div className="space-y-3">
          {[...Array(6)].map((_, index) => (
            <div key={index} className="flex items-center gap-4">
              <Skeleton className="h-4 w-64 shrink-0" />
              <Skeleton
                className="h-10 rounded"
                style={{ width: `${Math.max(20, 90 - index * 12)}%` }}
              />
              <Skeleton className="h-4 w-12 shrink-0" />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
