'use client';

import { useRouter } from 'next/navigation';
import { useState, useEffect, useMemo } from 'react';
import { toast } from 'sonner';
import {
  useTemplate,
  useUpdateTemplate,
  usePublishTemplate,
  useTestActionByTemplate,
  useTemplateVersions,
} from '../page.state';
import Loading from '@/app/components/base/loading';
import { LLMAction, LLMActionTemplate, LLMActionVersion, DEFAULT_INPUT_SCHEMA } from '../types';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import { AuthRole } from '@/types/auth';
import { ActionsDetailHeader } from './components/sections/header';
import { ActionsSidebar } from './components/sidebar';
import { UrlBar } from './components/sections/url-bar';
import { InputsSection } from './components/sections/inputs-section';
import { isValidUrl } from '@/lib/strings/isValidURL';
import { isSnakeCase } from '@/lib/strings/isSnakeCase';

// Bridge: convert template + draft into the LLMAction shape the existing
// sub-components (header, url-bar, inputs-section) expect.
const templateToLLMAction = (
  template: LLMActionTemplate,
  draft: LLMActionVersion | null,
): LLMAction => ({
  id: draft?.id ?? template.id,
  name: template.name,
  description: template.description,
  method: draft?.method ?? 'GET',
  url: draft?.url ?? '',
  headers: draft?.headers ?? [],
  input_schema: draft?.input_schema ?? DEFAULT_INPUT_SCHEMA,
  team_id: template.team_id,
  team: template.team_id,
  created_at: template.created_at,
  updated_at: draft?.updated_at ?? template.updated_at,
  status: template.versions_count > 0 ? 'LIVE' : 'DRAFT',
  is_available_to_llm: false,
});

const CustomActionForm = ({ params }: { params: { action_id: string } }) => {
  const router = useRouter();
  const templateId = params.action_id;

  // Fetch the single template by ID
  const { data: template, isLoading: templateLoading } = useTemplate(templateId);
  const { data: versions } = useTemplateVersions(templateId);
  const { mutateAsync: updateTemplateMutation } = useUpdateTemplate();
  const { mutateAsync: publishTemplateMutation } = usePublishTemplate();
  const testMutation = useTestActionByTemplate();

  const draft = template?.draft ?? null;

  // Local state bridging template data to the existing component interface
  const [selectedAction, setSelectedAction] = useState<LLMAction | null>(null);
  const [activeTab, setActiveTab] = useState<string>('headers');
  const [testResult, setTestResult] = useState<any>(null);
  const [testLoading, setTestLoading] = useState(false);
  const [selectedVersionView, setSelectedVersionView] = useState<'draft' | string>('draft');

  // Local state for test body and schema
  const [testBody, setTestBody] = useState<string>('{}');
  const [schema, setSchema] = useState<string>(() => {
    try {
      return JSON.stringify(DEFAULT_INPUT_SCHEMA, null, 2);
    } catch {
      return '{}';
    }
  });

  // Derive whether we're viewing the draft or an immutable published version
  const isDraftView = selectedVersionView === 'draft';
  const viewingVersion = useMemo(() => {
    if (isDraftView || !versions) return null;
    return versions.find((v) => v.id === selectedVersionView) ?? null;
  }, [isDraftView, selectedVersionView, versions]);

  // Sync template data into local state when loaded
  useEffect(() => {
    if (template) {
      const action = templateToLLMAction(template, draft);
      setSelectedAction(action);
      try {
        setSchema(JSON.stringify(action.input_schema || DEFAULT_INPUT_SCHEMA, null, 2));
      } catch {
        // keep existing
      }
    }
  }, [template?.id, draft?.updated_at]);

  // Handlers for UrlBar
  const handleMethodChange = (method: string) => {
    if (!selectedAction) return;
    setSelectedAction((prev) => (prev ? { ...prev, method: method as LLMAction['method'] } : prev));
  };
  const handleUrlChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setSelectedAction((prev) => (prev ? { ...prev, url: e.target.value } : prev));
  };

  const handleSaveDraft = async (showToast = true) => {
    if (!selectedAction || !template) return false;
    try {
      if (!isSnakeCase(selectedAction.name)) {
        toast.warning('API name must be in snake_case format');
        return false;
      }

      await updateTemplateMutation({
        template_id: template.id,
        name: selectedAction.name,
        description: selectedAction.description,
        method: selectedAction.method,
        url: selectedAction.url,
        headers: selectedAction.headers,
        input_schema: selectedAction.input_schema,
      });

      if (showToast) {
        toast.success('Draft saved');
      }
      return true;
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'Error saving draft');
      return false;
    }
  };

  const handlePublish = async () => {
    if (!template) return;
    try {
      // Save draft first
      const saved = await handleSaveDraft(false);
      if (!saved) return;

      await publishTemplateMutation(template.id);
      toast.success('API published successfully');
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'Failed to publish');
    }
  };

  const handleTest = async () => {
    if (!selectedAction || !template) return;
    setTestLoading(true);

    try {
      if (!isValidUrl(selectedAction.url)) {
        toast.error('Invalid URL format');
        return;
      }

      // Save draft first
      const saved = await handleSaveDraft(false);
      if (!saved) {
        setTestLoading(false);
        return;
      }

      setTestResult(null);

      const result = await testMutation.mutateAsync({
        template_id: template.id,
        testValues: testBody,
      });

      setTestResult(result);
    } catch (error) {
      console.error('Error in handleTest:', error);
    } finally {
      setTestLoading(false);
    }
  };

  // Handlers for InputsSection
  const handleHeadersChange = (headers: { key: string; value: string }[]) => {
    setSelectedAction((prev) => (prev ? { ...prev, headers } : prev));
  };
  const handleSchemaChange = (value: string) => {
    setSchema(value);
    try {
      const parsedSchema = JSON.parse(value);
      setSelectedAction((prev) => (prev ? { ...prev, input_schema: parsedSchema } : prev));
    } catch {
      // Invalid JSON, don't update
    }
  };
  const handleTestBodyChange = (value: string) => {
    setTestBody(value);
  };

  if (templateLoading) {
    return <Loading />;
  }

  if (!template && !templateLoading) {
    toast.error('API not found');
    router.push('/actions');
    return null;
  }

  return (
    <div className="h-screen flex flex-col bg-background">
      {/* Header */}
      <div className="px-6 py-4 border-b border-border">
        <ActionsDetailHeader
          selectedAction={selectedAction}
          setSelectedAction={setSelectedAction}
          setTestResult={setTestResult}
          testValues={testBody}
          setTestLoading={setTestLoading}
          onSaveDraft={handleSaveDraft}
          onPublish={handlePublish}
          template={template ?? null}
          versions={versions}
          isDraftView={isDraftView}
        />
      </div>

      {/* Sidebar + Main Content */}
      <div className="flex-1 overflow-hidden flex">
        <ActionsSidebar
          template={template!}
          versions={versions ?? null}
          selectedVersion={selectedVersionView}
          onSelectVersion={setSelectedVersionView}
          selectedAction={selectedAction}
          setSelectedAction={setSelectedAction}
        />

        <div className="flex-1 overflow-y-auto px-6 py-4">
          {!isDraftView && viewingVersion && (
            <div className="mb-4 flex items-center gap-2">
              <span className="text-xs font-semibold text-secondary bg-background-secondary border border-border px-2 py-1 rounded-md">
                Viewing v{viewingVersion.version}
              </span>
              <span className="text-xs text-secondary">(read-only)</span>
            </div>
          )}
          <div className={!isDraftView ? 'pointer-events-none opacity-70' : ''}>
            <UrlBar
              method={viewingVersion?.method ?? selectedAction?.method ?? 'GET'}
              url={viewingVersion?.url ?? selectedAction?.url ?? ''}
              onMethodChange={handleMethodChange}
              onUrlChange={handleUrlChange}
              onTest={handleTest}
              loading={testLoading}
            />
            <InputsSection
              headers={viewingVersion?.headers ?? selectedAction?.headers ?? []}
              onHeadersChange={handleHeadersChange}
              schema={
                viewingVersion ? JSON.stringify(viewingVersion.input_schema ?? {}, null, 2) : schema
              }
              onSchemaChange={handleSchemaChange}
              testBody={testBody}
              onTestBodyChange={handleTestBodyChange}
              testResult={testResult}
              onTest={handleTest}
              activeTab={activeTab}
              setActiveTab={setActiveTab}
              loading={testLoading}
            />
          </div>
        </div>
      </div>
    </div>
  );
};

export default withProtectedRoute(CustomActionForm, AuthRole.MEMBER);
