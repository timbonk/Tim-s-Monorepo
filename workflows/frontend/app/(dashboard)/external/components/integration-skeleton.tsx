import { Card, CardContent, CardFooter } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';

const IntegrationCardSkeleton = () => {
  return (
    <Card className="relative flex flex-col justify-between group h-52">
      <CardContent className="h-3/5 p-6">
        <div className="flex items-start space-x-4">
          <Skeleton className="h-10 w-10 rounded-md" />
          <div className="space-y-2 flex-1">
            <Skeleton className="h-6 w-32" />
            <Skeleton className="h-4 w-full" />
          </div>
        </div>
      </CardContent>
      <CardFooter className="h-2/5 px-6 py-4 flex justify-between items-center">
        <Skeleton className="h-8 w-24" />
        <Skeleton className="h-9 w-20" />
      </CardFooter>
    </Card>
  );
};

export const IntegrationGridSkeleton = () => {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
      {[...Array(4)].map((_, index) => (
        <IntegrationCardSkeleton key={index} />
      ))}
    </div>
  );
};
