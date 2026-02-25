import { cn } from '@/lib/utils';
import { AudioLines } from 'lucide-react';

export type DisplayCard = {
  className?: string;
  icon?: React.ReactNode;
  title?: string;
  description?: string;
  date?: string;
  iconClassName?: string;
  titleClassName?: string;
};

interface DisplayCardProps extends DisplayCard {}

export const DisplayCard = ({
  className,
  icon = <AudioLines className="size-4 text-green-300" />,
  title = 'Featured',
  description = 'This is a skewed card with some text',
  date = 'AI Agent',
  iconClassName = 'text-green-500',
  titleClassName = 'text-green-500',
}: DisplayCardProps) => {
  return (
    <div
      className={cn(
        "relative flex h-36 w-[22rem] -skew-y-[8deg] select-none flex-col justify-between rounded-xl border-2 bg-muted/70 backdrop-blur-sm px-4 py-3 transition-all duration-700 after:absolute after:-right-1 after:top-[-5%] after:h-[110%] after:w-[20rem] after:bg-gradient-to-l after:from-background after:to-transparent after:content-[''] hover:border-white/20 hover:bg-muted [&>*]:flex [&>*]:items-center [&>*]:gap-2",
        className,
      )}
    >
      <div>
        <span
          className={cn(
            'relative inline-block rounded-full p-1',
            iconClassName.replace('text-', 'bg-').replace('500', '900'),
          )}
        >
          {icon}
        </span>
        <p className={cn('text-lg', titleClassName)}>{title}</p>
      </div>
      <p className="whitespace-nowrap text-lg">{description}</p>
      <p className="text-muted-foreground">{date}</p>
    </div>
  );
};
