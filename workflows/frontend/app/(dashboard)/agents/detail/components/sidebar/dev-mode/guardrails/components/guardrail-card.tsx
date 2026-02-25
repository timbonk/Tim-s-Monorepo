import { GuardrailHandleMethod, type Guardrail } from '@/app/(dashboard)/agents/types';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { cn } from '@/lib/utils';
import { Shield, Trash2 } from 'lucide-react';

interface GuardrailCardProps {
  guardrail: Guardrail;
  onHandleMethodChange?: (method: GuardrailHandleMethod) => void;
  onDelete?: () => void;
}

export const GuardrailCard = ({
  guardrail,
  onHandleMethodChange,
  onDelete,
}: GuardrailCardProps) => {
  return (
    <Card className="bg-background-secondary border-border/60">
      <CardHeader>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Shield className="h-5 w-5 text-blue-600 dark:text-blue-400" />
            <CardTitle className="text-lg font-semibold text-primary">{guardrail.name}</CardTitle>
          </div>
          <Badge
            variant="secondary"
            className={cn(
              'px-2 py-1',
              guardrail.handle_method === GuardrailHandleMethod.RETRY
                ? 'bg-blue-500/20 text-blue-600 dark:text-blue-400'
                : 'bg-brand-500/20 text-brand-600 dark:text-brand-400',
            )}
          >
            {guardrail.handle_method === GuardrailHandleMethod.RETRY ? 'Retry' : 'Transfer'}
          </Badge>
        </div>
        <CardDescription className="text-secondary">{guardrail.trigger}</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="flex items-center justify-between">
          <Select
            defaultValue={guardrail.handle_method}
            onValueChange={(value) => onHandleMethodChange?.(value as GuardrailHandleMethod)}
          >
            <SelectTrigger className="w-[180px] bg-background-color border-border/60">
              <SelectValue placeholder="Select handling" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={GuardrailHandleMethod.RETRY}>Retry</SelectItem>
              <SelectItem value={GuardrailHandleMethod.TRANSFER}>Transfer</SelectItem>
            </SelectContent>
          </Select>
          <Button
            variant="ghost"
            size="icon"
            className="text-red-600 dark:text-red-400 hover:text-red-700 dark:hover:text-red-300 hover:bg-red-100 dark:hover:bg-red-900/20"
            onClick={onDelete}
          >
            <Trash2 className="h-5 w-5" />
          </Button>
        </div>
      </CardContent>
    </Card>
  );
};
