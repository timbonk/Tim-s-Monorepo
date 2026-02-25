import React from 'react';
import { Check } from 'lucide-react';
import type { DomainStatus } from '@/api/domains';

interface DomainStatusBadgeProps {
  status: DomainStatus;
}

export const DomainStatusBadge: React.FC<DomainStatusBadgeProps> = ({ status }) => {
  const base = 'inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium';

  switch (status) {
    case 'verified':
      return (
        <span
          className={`${base} bg-green-100 text-green-800 dark:bg-emerald-950/50 dark:text-emerald-300`}
        >
          <Check className="h-3 w-3" />
          Verified
        </span>
      );
    case 'pending':
      return (
        <span
          className={`${base} bg-amber-100 text-amber-800 dark:bg-amber-950/40 dark:text-amber-300`}
        >
          Pending
        </span>
      );
    case 'failed':
      return (
        <span className={`${base} bg-red-100 text-red-800 dark:bg-red-950/40 dark:text-red-300`}>
          Failed
        </span>
      );
    case 'temporary_failure':
      return (
        <span
          className={`${base} bg-orange-100 text-orange-800 dark:bg-orange-950/40 dark:text-orange-300`}
        >
          Temporary failure
        </span>
      );
    default:
      return (
        <span
          className={`${base} bg-slate-100 text-slate-800 dark:bg-slate-900/60 dark:text-slate-200`}
        >
          Not started
        </span>
      );
  }
};
