'use client';

import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { ChevronRight, Save, UploadCloud, Lock } from 'lucide-react';
import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import type { SharedPolicyTemplate } from '../../types';
import { cn } from '@/lib/utils';

interface TemplateHeaderNavProps {
  template: SharedPolicyTemplate;
  templates: SharedPolicyTemplate[];
  isDraftView: boolean;
  hasUnsavedEdits: boolean;
  onSaveDraft: () => void;
  onPublish: () => void;
  isSaving: boolean;
  isPublishing: boolean;
  isComputingVersion: string | null;
  onNavigateToTemplate?: (templateId: string) => void;
}

export const TemplateHeaderNav = ({
  template,
  templates,
  isDraftView,
  hasUnsavedEdits,
  onSaveDraft,
  onPublish,
  isSaving,
  isPublishing,
  isComputingVersion,
  onNavigateToTemplate,
}: TemplateHeaderNavProps) => {
  const router = useRouter();

  return (
    <div className="border-b bg-background shadow-sm">
      <div className="px-8 py-5 flex items-center justify-between">
        <div className="flex items-center gap-3 min-w-0">
          <Link
            href="/shared_policies"
            className="text-xl font-semibold text-muted-foreground hover:text-foreground transition-colors flex-shrink-0"
          >
            Shared policies
          </Link>
          <ChevronRight className="h-5 w-5 text-muted-foreground/50 flex-shrink-0" />
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button className="text-xl font-semibold text-foreground hover:text-primary transition-colors truncate cursor-pointer">
                {template.name}
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="start" className="w-[300px] max-h-[400px] overflow-y-auto">
              {templates.length === 0 ? (
                <div className="px-2 py-4 text-sm text-muted-foreground text-center">
                  No shared policies available
                </div>
              ) : (
                templates.map((t) => (
                  <DropdownMenuItem
                    key={t.id}
                    onClick={() => {
                      if (onNavigateToTemplate) {
                        onNavigateToTemplate(t.id);
                      } else {
                        router.push(`/shared_policies/${t.id}`);
                      }
                    }}
                    className={cn('cursor-pointer', t.id === template.id && 'bg-accent')}
                  >
                    <div className="flex flex-col gap-0.5 w-full">
                      <div className="font-medium">{t.name}</div>
                      {t.description && (
                        <div className="text-xs text-muted-foreground truncate">
                          {t.description}
                        </div>
                      )}
                    </div>
                  </DropdownMenuItem>
                ))
              )}
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
        <div className="flex items-center gap-3 flex-shrink-0 min-h-[36px]">
          {isDraftView ? (
            <>
              <Button
                variant="outline"
                onClick={onSaveDraft}
                disabled={isSaving || !hasUnsavedEdits}
                className={cn(
                  'h-9 bg-background-secondary border-border text-secondary hover:bg-hover hover:text-primary hover:border-border',
                  hasUnsavedEdits && 'border-yellow-500/40 bg-yellow-500/5',
                )}
              >
                <Save
                  className={cn(
                    'mr-2 h-4 w-4',
                    hasUnsavedEdits && 'text-yellow-600 dark:text-yellow-400',
                  )}
                />
                {isSaving ? 'Saving...' : hasUnsavedEdits ? 'Save Draft' : 'Draft Saved'}
              </Button>
              <Button
                onClick={onPublish}
                disabled={isPublishing || Boolean(isComputingVersion)}
                className="h-9 bg-blue-600 hover:bg-blue-700 text-white dark:text-white border-0"
              >
                <UploadCloud className="mr-2 h-4 w-4" />
                {isComputingVersion
                  ? 'Computing...'
                  : isPublishing
                    ? 'Publishing...'
                    : 'Publish Version'}
              </Button>
            </>
          ) : (
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-md bg-background-secondary/60 border border-border">
              <div className="flex items-center gap-1.5">
                <div className="h-1.5 w-1.5 rounded-full bg-blue-500 animate-pulse" />
                <span className="text-xs font-semibold text-blue-600 dark:text-blue-400">
                  Published
                </span>
              </div>
              <div className="h-3 w-px bg-border" />
              <div className="flex items-center gap-1.5">
                <Lock className="h-3 w-3 text-secondary" />
                <span className="text-xs text-secondary">Read-only</span>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
