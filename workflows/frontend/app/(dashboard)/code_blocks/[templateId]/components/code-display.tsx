'use client';

import { useEffect, useMemo, useState } from 'react';
import CodeEditor from '@/components/inputs/CodeEditor';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { Copy, Code2, FileJson, Info, User, Clock, PencilLine, X, Save } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { SharedCodeVersion, SharedCodeTemplate } from '../../types';
import { BodySmall } from '@/components/typography/brand';
import { useMutation } from '@tanstack/react-query';
import { toast } from 'sonner';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { updateSharedCodeVersion } from '../../actions';
import { formatDate } from '@/lib/formatters/formatDate';

interface CodeDisplayProps {
  version: SharedCodeVersion;
  template?: SharedCodeTemplate;
  isLoading?: boolean;
  onUpdated?: () => void;
}

const CodeDisplay = ({ version, template, isLoading, onUpdated }: CodeDisplayProps) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [selectedTab, setSelectedTab] = useState<'code' | 'schema'>('code');
  const [isEditing, setIsEditing] = useState(false);
  const [codeValue, setCodeValue] = useState<string>(version.code || '');
  const [schemaValue, setSchemaValue] = useState<string>(
    version.input_schema ? JSON.stringify(version.input_schema, null, 2) : '{}',
  );
  const [commitMessage, setCommitMessage] = useState<string>(version.commit_message || '');
  const [schemaError, setSchemaError] = useState<string | null>(null);

  // Reset local edit state when switching versions
  useEffect(() => {
    setIsEditing(false);
    setCodeValue(version.code || '');
    setSchemaValue(version.input_schema ? JSON.stringify(version.input_schema, null, 2) : '{}');
    setCommitMessage(version.commit_message || '');
    setSchemaError(null);
  }, [version.id]);

  const handleCopyCode = async () => {
    await navigator.clipboard.writeText(version.code);
    toast.success('Code copied to clipboard');
  };

  const handleCopySchema = async () => {
    const schemaStr = JSON.stringify(version.input_schema, null, 2);
    await navigator.clipboard.writeText(schemaStr);
    toast.success('Schema copied to clipboard');
  };

  const schemaJson = useMemo(() => {
    return version.input_schema ? JSON.stringify(version.input_schema, null, 2) : '{}';
  }, [version.input_schema]);

  const hasDraft = version.is_draft;

  const updateMutation = useMutation({
    mutationFn: async () => {
      if (!accessToken) throw new Error('No access token');
      // Validate schema and build minimal payload of changes
      let parsed: any = undefined;
      let includeSchema = false;
      if (schemaValue?.trim()) {
        try {
          parsed = JSON.parse(schemaValue);
          const prev = version.input_schema;
          const prevStr = prev === undefined ? undefined : JSON.stringify(prev);
          const nextStr = JSON.stringify(parsed);
          includeSchema = prevStr !== nextStr;
        } catch (e) {
          setSchemaError('Input schema must be valid JSON');
          throw new Error('Input schema must be valid JSON');
        }
      } else {
        // Empty string treated as clearing schema
        includeSchema = version.input_schema !== undefined;
      }

      const body: any = { version_id: version.id };
      if (codeValue !== version.code) body.code = codeValue;
      if (includeSchema) body.input_schema = schemaValue?.trim() ? parsed : null;
      if ((commitMessage || '') !== (version.commit_message || '')) {
        body.commit_message = commitMessage; // allow empty string to clear
      }
      if (!body.code && body.input_schema === undefined && body.commit_message === undefined) {
        // Nothing changed
        toast.info('No changes to save');
        return Promise.resolve(version);
      }
      return updateSharedCodeVersion(accessToken, body);
    },
    onSuccess: () => {
      toast.success('Draft updated');
      setIsEditing(false);
      setSchemaError(null);
      onUpdated?.();
    },
    onError: (err: any) => {
      toast.error(err?.message || 'Failed to update draft');
    },
  });

  if (isLoading) {
    return (
      <div className="h-full flex items-center justify-center">
        <div className="animate-pulse space-y-4 w-full max-w-4xl">
          <div className="h-8 bg-gradient-to-r from-muted/50 to-muted/30 rounded-lg w-1/3"></div>
          <div className="h-4 bg-muted/40 rounded w-2/3"></div>
          <div className="h-96 bg-gradient-to-b from-muted/30 to-muted/10 rounded-xl"></div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-hidden bg-background flex flex-col min-h-0">
      {/* Header */}
      <div className="pb-4">
        <div className="flex items-start justify-between mb-3">
          <div>
            <h2 className="text-2xl font-bold mb-2 text-foreground">
              {template?.name || 'Shared Code'}
            </h2>
            {template?.description && (
              <BodySmall className="text-muted-foreground/80">{template.description}</BodySmall>
            )}
          </div>
          <div className="flex items-center gap-2">
            <Badge
              variant="outline"
              className="text-sm border-primary/20 bg-primary/5 text-primary"
            >
              {version.is_draft ? 'Draft' : `v${version.version}`}
            </Badge>
            {version.is_draft ? (
              <Badge className="bg-gradient-to-r from-amber-500/20 to-amber-600/20 text-amber-700 dark:text-amber-400 border-amber-500/30">
                Unpublished
              </Badge>
            ) : (
              <Badge className="bg-zinc-800 hover:bg-zinc-700 text-zinc-100 border border-zinc-600 shadow-sm">
                Published
              </Badge>
            )}
            {hasDraft &&
              (isEditing ? (
                <div className="flex items-center gap-2 ml-2">
                  <Button
                    size="sm"
                    className="bg-zinc-200 hover:bg-white text-zinc-900 border border-zinc-300 hover:border-zinc-400 shadow-sm hover:shadow-md transition-all font-medium"
                    onClick={() => updateMutation.mutate()}
                    disabled={updateMutation.isPending || !!schemaError}
                  >
                    <Save className="h-4 w-4 mr-1" />
                    {updateMutation.isPending ? 'Saving...' : 'Save'}
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      setIsEditing(false);
                      setCodeValue(version.code || '');
                      setSchemaValue(schemaJson);
                      setCommitMessage(version.commit_message || '');
                      setSchemaError(null);
                    }}
                    disabled={updateMutation.isPending}
                  >
                    <X className="h-4 w-4 mr-1" />
                    Cancel
                  </Button>
                </div>
              ) : (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setIsEditing(true)}
                  className="ml-2"
                >
                  <PencilLine className="h-4 w-4 mr-1" />
                  Edit Draft
                </Button>
              ))}
          </div>
        </div>

        {isEditing ? (
          <div className="border-l-2 border-zinc-700 pl-4 py-2">
            <div className="flex items-center gap-2 mb-1">
              <Info className="h-3.5 w-3.5 text-zinc-500" />
              <span className="text-xs font-medium text-zinc-500 uppercase tracking-wider">
                Commit Message
              </span>
            </div>
            <Input
              value={commitMessage}
              onChange={(e) => setCommitMessage(e.target.value)}
              placeholder="Describe your changes (optional)"
              disabled={updateMutation.isPending}
            />
          </div>
        ) : version.commit_message ? (
          <div className="border-l-2 border-zinc-700 pl-4 py-2">
            <div className="flex items-center gap-2 mb-1">
              <Info className="h-3.5 w-3.5 text-zinc-500" />
              <span className="text-xs font-medium text-zinc-500 uppercase tracking-wider">
                Notes
              </span>
            </div>
            <p className="text-sm text-zinc-300 leading-relaxed">{version.commit_message}</p>
          </div>
        ) : null}

        <div className="flex items-center gap-4 text-sm">
          <div className="flex items-center gap-2">
            <User className="h-3.5 w-3.5 text-zinc-500" />
            <span className="text-zinc-500">Created by</span>
            <span className="font-medium text-zinc-300">
              {version.created_by_name || 'Unknown'}
            </span>
          </div>
          <div className="w-px h-4 bg-zinc-700" />
          <div className="flex items-center gap-2">
            <Clock className="h-3.5 w-3.5 text-zinc-500" />
            <span className="text-zinc-500">on</span>
            <span className="font-medium text-zinc-300">{formatDate(version.created_at)}</span>
          </div>
        </div>
      </div>

      {/* Tabs */}
      <Tabs
        value={selectedTab}
        onValueChange={(v) => setSelectedTab(v as 'code' | 'schema')}
        className="flex-1 flex flex-col min-h-0"
      >
        <TabsList className="mb-4 w-fit">
          <TabsTrigger
            value="code"
            className="relative pb-3 after:absolute after:bottom-0 after:left-0 after:right-0 after:h-[2px] after:bg-primary after:scale-x-0 after:origin-left after:transition-transform after:duration-300 data-[state=active]:after:scale-x-100"
          >
            <Code2 className="h-3.5 w-3.5 mr-1.5" />
            Code
          </TabsTrigger>
          <TabsTrigger
            value="schema"
            className="relative pb-3 after:absolute after:bottom-0 after:left-0 after:right-0 after:h-[2px] after:bg-primary after:scale-x-0 after:origin-left after:transition-transform after:duration-300 data-[state=active]:after:scale-x-100"
          >
            <FileJson className="h-3.5 w-3.5 mr-1.5" />
            Schema
          </TabsTrigger>
        </TabsList>

        {/* Code Tab Content */}
        <TabsContent value="code" className="flex-1 mt-0 overflow-hidden">
          <div className="h-full rounded-lg border overflow-auto relative group">
            <Button
              variant="ghost"
              size="sm"
              className={cn(
                'absolute top-3 right-3 z-10',
                'opacity-0 group-hover:opacity-100 transition-all duration-200',
                'bg-background-secondary/90 backdrop-blur-sm hover:bg-hover border border-border/60',
                'text-secondary hover:text-primary',
              )}
              onClick={handleCopyCode}
            >
              <Copy className="h-4 w-4 mr-2" />
              Copy
            </Button>
            <CodeEditor
              value={isEditing ? codeValue : version.code}
              onChange={(val) => isEditing && setCodeValue(val)}
              language="python"
              disabled={!isEditing}
            />
          </div>
        </TabsContent>

        {/* Schema Tab Content */}
        <TabsContent value="schema" className="flex-1 mt-0 overflow-hidden">
          <div className="h-full rounded-lg border overflow-auto relative group">
            <Button
              variant="ghost"
              size="sm"
              className={cn(
                'absolute top-3 right-3 z-10',
                'opacity-0 group-hover:opacity-100 transition-all duration-200',
                'bg-background-secondary/90 backdrop-blur-sm hover:bg-hover border border-border/60',
                'text-secondary hover:text-primary',
              )}
              onClick={handleCopySchema}
            >
              <Copy className="h-4 w-4 mr-2" />
              Copy
            </Button>
            <CodeEditor
              value={isEditing ? schemaValue : schemaJson}
              onChange={(val) => {
                if (isEditing) {
                  setSchemaValue(val);
                  try {
                    JSON.parse(val);
                    setSchemaError(null);
                  } catch (e) {
                    setSchemaError('Invalid JSON');
                  }
                }
              }}
              language="json-schema"
              disabled={!isEditing}
            />
            {isEditing && schemaError && (
              <div className="px-3 py-2 text-xs text-amber-400 bg-amber-500/10 border-t border-amber-500/30">
                {schemaError}
              </div>
            )}
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
};

export default CodeDisplay;
