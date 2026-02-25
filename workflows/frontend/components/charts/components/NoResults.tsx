import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { FileX2 } from 'lucide-react';

export const NoResults = ({ height = 400 }: { height?: number }) => {
  return (
    <Card className="bg-background-secondary transition-all duration-100 border-none h-full rounded-xl">
      <div className="absolute inset-0 bg-gradient-to-br from-neutral-400/10 dark:from-slate-500/10 to-transparent pointer-events-none" />
      <CardContent
        className="flex flex-col items-center justify-center h-full gap-2"
        style={{ height }}
      >
        <FileX2 className="h-8 w-8 text-muted-foreground/50" />
        <p className="text-muted-foreground font-medium">No results found</p>
        <p className="text-sm text-muted-foreground/75">Try adjusting your filters</p>
      </CardContent>
    </Card>
  );
};
