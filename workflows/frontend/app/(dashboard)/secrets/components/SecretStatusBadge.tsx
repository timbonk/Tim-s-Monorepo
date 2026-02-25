import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';

import type { Secret } from '../types';

export function SecretStatusBadge({ status }: { status: Secret['status'] }) {
  return (
    <Badge
      className={cn(
        'text-xs border-0',
        status === 'active' ? 'bg-emerald-500/20 text-emerald-300' : 'bg-gray-500/20 text-gray-400',
      )}
    >
      {status === 'active' ? 'Active' : 'Disabled'}
    </Badge>
  );
}
