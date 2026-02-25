import { Card, CardContent, CardFooter, CardHeader } from '@/components/ui/card';
import { File } from 'lucide-react';
import { Icon } from '@/components/typography/brand';

export const KnowledgeBaseCardSkeleton = () => {
  return (
    <Card className="group w-full h-[220px] relative overflow-hidden rounded-md flex">
      {/* Left side image area */}
      <div className="w-1/3 h-full relative">
        <div className="absolute inset-0 bg-gradient-to-br from-theme-purple-400/30 via-theme-purple-300/15 to-theme-purple-500/10 flex items-center justify-center">
          <div className="flex p-4 bg-white/10 backdrop-blur-sm w-full h-full justify-center items-center">
            <Icon size="xl" className="w-20 h-20 text-theme-purple-500/40" icon={<File />} />
          </div>
        </div>
      </div>

      {/* Right side content */}
      <div className="w-2/3 flex flex-col p-0 h-[220px]">
        <CardHeader className="pt-4 pb-1 flex flex-col justify-between">
          <div>
            <div className="h-6 w-3/4 mb-2 bg-skeleton rounded animate-pulse" />
            <div className="mt-2">
              <div className="h-4 w-full bg-skeleton rounded animate-pulse" />
              <div className="h-4 w-5/6 mt-1 bg-skeleton rounded animate-pulse" />
              <div className="h-4 w-4/6 mt-1 bg-skeleton rounded animate-pulse" />
            </div>
          </div>
          <div className="flex pt-2 items-center">
            <div className="h-5 w-8 bg-skeleton rounded-full animate-pulse" />
            <div className="h-4 w-20 ml-1 bg-skeleton rounded animate-pulse" />
          </div>
        </CardHeader>

        <CardFooter className="pt-2 pb-2 border-t border-border/50 mt-auto flex-col items-start">
          <div className="flex flex-col gap-1 w-full">
            <div className="flex items-center">
              <div className="h-4 w-16 bg-skeleton rounded animate-pulse" />
              <div className="h-4 w-24 ml-1 bg-skeleton rounded animate-pulse" />
            </div>
            <div className="flex items-center">
              <div className="h-4 w-16 bg-skeleton rounded animate-pulse" />
              <div className="h-4 w-28 ml-1 bg-skeleton rounded animate-pulse" />
            </div>
          </div>
        </CardFooter>
      </div>
      <div className="absolute top-2 right-2">
        <div className="h-8 w-8 bg-skeleton rounded-md opacity-30 animate-pulse" />
      </div>
    </Card>
  );
};

export const KnowledgeBaseSkeletonGrid = () => {
  return (
    <div className="grid md:grid-cols-1 lg:grid-cols-2 gap-4">
      {[...Array(6)].map((_, index) => (
        <KnowledgeBaseCardSkeleton key={index} />
      ))}
    </div>
  );
};
