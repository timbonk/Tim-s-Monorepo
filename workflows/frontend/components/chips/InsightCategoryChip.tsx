import React from 'react';
import { cn } from '@/lib/utils';
import { Badge } from '../ui/badge';
import { InsightRunCategory } from '@/app/(dashboard)/insights/types';

interface InsightCategoryChipProps {
  category?: InsightRunCategory | null;
  className?: string;
}

// Centralized color mapping for each insight category
const CATEGORY_COLOR_CLASSES: Record<InsightRunCategory, string> = {
  [InsightRunCategory.POLICY_MODIFICATION]:
    'text-blue-500 bg-blue-500/10 border border-blue-500/20',
  [InsightRunCategory.KNOWLEDGE_GAP]: 'text-amber-500 bg-amber-500/10 border border-amber-500/20',
  [InsightRunCategory.OTHER]: 'text-slate-400 bg-slate-400/10 border border-slate-400/20',
};

/**
 * A reusable badge component for rendering insight categories (e.g., policy_modification, knowledge_gap).
 * Keeps the styling logic in one place to avoid duplication.
 */
export const InsightCategoryChip = ({ category, className }: InsightCategoryChipProps) => {
  if (!category) return null;

  // Retrieve color classes from mapping (falls back to gray if unmatched)
  const colorClass =
    CATEGORY_COLOR_CLASSES[category as InsightRunCategory] ??
    CATEGORY_COLOR_CLASSES[InsightRunCategory.OTHER];

  // Human-readable label – replace underscores and capitalize words
  const label = category.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());

  return (
    <Badge
      variant="secondary"
      className={cn(
        'inline-flex items-center gap-1 text-xs font-semibold rounded-full px-2 py-0.5 whitespace-nowrap',
        colorClass,
        className,
      )}
    >
      {label}
    </Badge>
  );
};
