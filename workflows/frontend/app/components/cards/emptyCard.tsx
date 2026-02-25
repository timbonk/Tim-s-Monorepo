import { LucideIcon } from 'lucide-react';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Body, BodySmall, Heading5 } from '@/components/typography/brand';

interface ButtonConfig {
  label: string;
  onClick: () => void;
  variant?: 'default' | 'destructive' | 'outline' | 'secondary' | 'ghost' | 'link';
  icon?: LucideIcon;
  disabled?: boolean;
}

interface EmptyCardProps {
  header: string;
  description?: string;
  icon?: LucideIcon;
  className?: string;
  buttons?: ButtonConfig[];
}

export const EmptyCard = ({
  header,
  description,
  icon: Icon,
  className,
  buttons,
}: EmptyCardProps) => {
  const hasList = description && description.includes('\n') && description.includes('-');

  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center p-8 text-center h-full my-auto',
        className,
      )}
    >
      {Icon && (
        <div className="rounded-full bg-muted p-3 mb-4">
          <Icon className="h-6 w-6 text-muted-foreground" />
        </div>
      )}
      <Heading5 className="">{header}</Heading5>
      {hasList ? (
        // Preserve newlines by splitting and mapping each line
        <div className="w-full my-2">
          {description.split('\n').map((line, index) => (
            <Body
              key={index}
              isSecondary={true}
              className={cn(line.trim().startsWith('-') ? 'text-left mt-1' : 'text-center')}
            >
              {line}
            </Body>
          ))}
        </div>
      ) : description ? (
        <p className="mt-2 text-sm text-muted-foreground">{description}</p>
      ) : null}
      {buttons && buttons.length > 0 && (
        <div className="flex gap-2 mt-4">
          {buttons.map((button, index) => (
            <Button
              key={index}
              onClick={button.onClick}
              variant={
                button.variant ||
                (buttons.length === 1 ? 'default' : index === 0 ? 'default' : 'outline')
              }
              size="sm"
              disabled={button.disabled}
            >
              {button.icon && <button.icon className="h-4 w-4" />}
              {button.label}
            </Button>
          ))}
        </div>
      )}
    </div>
  );
};
