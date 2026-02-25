'use client';

import {
  SessionAnalysisConfig,
  SentimentCategory,
  ResolutionStatus,
} from '@/app/(dashboard)/agents/types';
import { TextContainer } from '@/components/containers/TextContainer';
import { Body, BodySmall, Heading5 } from '@/components/typography/brand';
import { Textarea } from '@/components/ui/textarea';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { cn } from '@/lib/utils';
import { useAtom, useAtomValue } from 'jotai';
import { selectedAgentAtom, isDevModeAtom } from '@/jotai/agents';
import { useRef, useState, useEffect } from 'react';
import { Button } from '@/components/ui/button';
import { Save } from 'lucide-react';
import { updateAgent } from '@/app/(dashboard)/agents/actions';
import { activeOrgTokenAtom } from '@/jotai/auth';
import useGetFullName from '@/hooks/auth/useGetFullName';
import { toast } from 'sonner';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

// Helper function to convert enum key to display name
const getDisplayName = (key: string): string => {
  return key
    .split('_')
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1).toLowerCase())
    .join(' ');
};

// Descriptions for sentiment categories - now shorter micro-subtitles
const SENTIMENT_DESCRIPTIONS: Record<SentimentCategory, string> = {
  [SentimentCategory.VERY_HAPPY]: 'Delighted & extremely satisfied',
  [SentimentCategory.HAPPY]: 'Satisfied & positive experience',
  [SentimentCategory.NEUTRAL]: 'Neither satisfied nor dissatisfied',
  [SentimentCategory.UNHAPPY]: 'Frustrated & negative experience',
};

// Descriptions for resolution statuses - now shorter micro-subtitles
const RESOLUTION_DESCRIPTIONS: Record<ResolutionStatus, string> = {
  [ResolutionStatus.RESOLVED]: 'Issue successfully addressed',
  [ResolutionStatus.ABANDONED]: 'Ended before resolution',
  [ResolutionStatus.NOT_APPLICABLE]: 'No specific issue to resolve',
};

// Color mapping for sentiment categories - updated with left border colors
const SENTIMENT_COLORS: Record<SentimentCategory, { bg: string; text: string; border: string }> = {
  [SentimentCategory.VERY_HAPPY]: {
    bg: 'bg-sentiment-very-happy/5',
    text: 'text-sentiment-very-happy',
    border: 'border-sentiment-very-happy',
  },
  [SentimentCategory.HAPPY]: {
    bg: 'bg-sentiment-happy/5',
    text: 'text-sentiment-happy',
    border: 'border-sentiment-happy',
  },
  [SentimentCategory.NEUTRAL]: {
    bg: 'bg-sentiment-neutral/5',
    text: 'text-sentiment-neutral',
    border: 'border-sentiment-neutral',
  },
  [SentimentCategory.UNHAPPY]: {
    bg: 'bg-sentiment-unhappy/5',
    text: 'text-sentiment-unhappy',
    border: 'border-sentiment-unhappy',
  },
};

// Color mapping for resolution statuses - updated with left border colors
const RESOLUTION_COLORS: Record<
  ResolutionStatus,
  { bg: string; text: string; bgChip: string; textChip: string; border: string }
> = {
  [ResolutionStatus.RESOLVED]: {
    bg: 'bg-green-500/5',
    text: 'text-green-500',
    bgChip: 'bg-green-500/40',
    textChip: 'text-green-100',
    border: 'border-green-500',
  },
  [ResolutionStatus.ABANDONED]: {
    bg: 'bg-violet-500/5',
    text: 'text-violet-500',
    bgChip: 'bg-violet-500/40',
    textChip: 'text-violet-100',
    border: 'border-violet-500',
  },
  [ResolutionStatus.NOT_APPLICABLE]: {
    bg: 'bg-background-secondary/5',
    text: 'text-secondary',
    bgChip: 'bg-background-secondary/40',
    textChip: 'text-primary',
    border: 'border-border',
  },
};

// NEW: Desired display order for sentiment categories
const SENTIMENT_ORDER: SentimentCategory[] = [
  SentimentCategory.VERY_HAPPY,
  SentimentCategory.HAPPY,
  SentimentCategory.NEUTRAL,
  SentimentCategory.UNHAPPY,
];

const SessionAnalysisConfiguration = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const fullName = useGetFullName();

  // Determine if dev mode is enabled for the current session
  const isDevMode = useAtomValue(isDevModeAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);
  const tabListRef = useRef<HTMLDivElement>(null);
  const [activeTab, setActiveTab] = useState('sentiment');

  // Local state for session analysis config (doesn't trigger autosave)
  const [localSessionAnalysisConfig, setLocalSessionAnalysisConfig] =
    useState<SessionAnalysisConfig>(() => {
      if (!selectedAgent?.session_analysis_config) {
        return {
          sentiment_categories: {} as Record<SentimentCategory, string>,
          resolution_statuses: {} as Record<ResolutionStatus, string>,
        };
      }
      return selectedAgent.session_analysis_config;
    });

  // Track if there are unsaved changes
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false);
  const [isSaving, setIsSaving] = useState(false);

  // Update local state when selectedAgent changes
  useEffect(() => {
    if (selectedAgent?.session_analysis_config) {
      setLocalSessionAnalysisConfig(selectedAgent.session_analysis_config);
      setHasUnsavedChanges(false);
    }
  }, [selectedAgent]);

  // Update local session analysis config handler (doesn't update selectedAgent)
  const updateLocalSessionAnalysisConfig = (field: keyof SessionAnalysisConfig, value: any) => {
    setLocalSessionAnalysisConfig((prev) => ({
      ...prev,
      [field]: value,
    }));
    setHasUnsavedChanges(true);
  };

  // Update sentiment category criteria (local state only)
  const updateSentimentCategory = (category: SentimentCategory, value: string) => {
    const updatedCategories = { ...localSessionAnalysisConfig.sentiment_categories };
    updatedCategories[category] = value;
    updateLocalSessionAnalysisConfig('sentiment_categories', updatedCategories);
  };

  // Update resolution status criteria (local state only)
  const updateResolutionStatus = (status: ResolutionStatus, value: string) => {
    const updatedStatuses = { ...localSessionAnalysisConfig.resolution_statuses };
    updatedStatuses[status] = value;
    updateLocalSessionAnalysisConfig('resolution_statuses', updatedStatuses);
  };

  // Manual save function
  const handleSave = async () => {
    if (!selectedAgent || !accessToken || !fullName) return;

    setIsSaving(true);
    try {
      // Create updated agent with session_analysis_config at top level (backend expects this)
      const updatedAgent = {
        ...selectedAgent,
        session_analysis_config: localSessionAnalysisConfig, // Send at top level
      };

      // Call update endpoint with isAutoSave=true (skips validation)
      const updatedAgentResponse = await updateAgent(accessToken, fullName, updatedAgent, true);

      // Update selectedAgent with the returned agent (which has the correct structure from backend)
      setSelectedAgent(updatedAgentResponse);
      setHasUnsavedChanges(false);

      toast.success('Session analysis configuration saved');
    } catch (error) {
      console.error('Error saving session analysis config:', error);
      toast.error('Failed to save session analysis configuration');
    } finally {
      setIsSaving(false);
    }
  };

  // Early return if no agent is selected
  if (!selectedAgent) return null;

  // Use local state instead of selectedAgent state
  const sentimentCategories = localSessionAnalysisConfig.sentiment_categories || {};
  const resolutionStatuses = localSessionAnalysisConfig.resolution_statuses || {};

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5 subheader="Customize how each category is classified." isBorder={true}>
        Session Analysis Configuration
      </Heading5>

      <Tabs
        defaultValue="sentiment"
        value={activeTab}
        onValueChange={setActiveTab}
        className="w-full"
      >
        <div className="flex items-center justify-between border-b border-border" ref={tabListRef}>
          <div>
            <TabsList className="bg-transparent flex w-full gap-2 p-0 h-auto">
              <TabsTrigger
                value="sentiment"
                className={cn(
                  'h-11 px-4 py-3 text-primary',
                  'data-[state=active]:border-b-[3px] data-[state=active]:border-primary',
                  'data-[state=active]:text-primary data-[state=active]:shadow-none',
                  'bg-transparent rounded-none transition-all duration-200',
                  'hover:bg-hover',
                  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-background',
                )}
              >
                Sentiment Analysis
              </TabsTrigger>
              <TabsTrigger
                value="resolution"
                className={cn(
                  'h-11 px-4 py-3 text-primary',
                  'data-[state=active]:border-b-[3px] data-[state=active]:border-primary',
                  'data-[state=active]:text-primary data-[state=active]:shadow-none',
                  'bg-transparent rounded-none transition-all duration-200',
                  'hover:bg-hover',
                  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-background',
                )}
              >
                Resolution Status
              </TabsTrigger>
            </TabsList>
          </div>
          {hasUnsavedChanges && (
            <Button onClick={handleSave} disabled={isSaving} size="sm">
              {isSaving ? 'Saving...' : 'Save Changes'}
              <Save className="ml-2 h-4 w-4" />
            </Button>
          )}
        </div>

        <TabsContent value="sentiment" className="space-y-4 mt-4">
          <div className="space-y-4">
            <Body>Sentiment Category Criteria</Body>

            {/* Sentiment Categories */}
            <div className="space-y-2.5">
              {SENTIMENT_ORDER.filter((cat) => cat in sentimentCategories).map((category) => {
                const criteria = sentimentCategories[category];
                const displayName = getDisplayName(category);
                const colors = SENTIMENT_COLORS[category];

                return (
                  <div
                    key={category}
                    className={cn(
                      'rounded-md p-3 transition-all border-l-4',
                      colors.border,
                      'focus-within:ring-2 focus-within:ring-primary/20 focus-within:ring-offset-2 focus-within:ring-offset-background',
                    )}
                  >
                    {/* Single metadata row with badge and micro-subtitle */}
                    <div className="flex items-center gap-3 mb-2.5">
                      <span
                        className={cn(
                          'px-2 py-0.5 rounded-md text-xs font-semibold',
                          colors.bg,
                          colors.text,
                        )}
                      >
                        {displayName}
                      </span>
                      <BodySmall className="text-secondary font-medium">
                        {SENTIMENT_DESCRIPTIONS[category]}
                      </BodySmall>
                    </div>

                    {/* Criteria input */}
                    <div>
                      <Textarea
                        placeholder="Leave blank to use default criteria"
                        value={criteria}
                        onChange={(e) => {
                          updateSentimentCategory(category, e.target.value);
                        }}
                        className={cn(
                          'resize-none bg-background-color border-border/60',
                          'placeholder:text-placeholder',
                          'focus:ring-2 focus:ring-primary/40 focus:ring-offset-0',
                          'focus:shadow-inner',
                        )}
                        rows={3}
                        disabled={isAgentDisabled}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </TabsContent>

        <TabsContent value="resolution" className="space-y-4 mt-4">
          <div className="space-y-4">
            <Body>Resolution Status Criteria</Body>

            {/* Resolution Statuses */}
            <div className="space-y-2.5">
              {Object.entries(resolutionStatuses)
                // Show NOT_APPLICABLE config only when dev-mode is enabled
                .filter(([key]) => {
                  const status = key as ResolutionStatus;
                  return !(status === ResolutionStatus.NOT_APPLICABLE && !isDevMode);
                })
                .map(([key, criteria]) => {
                  const status = key as ResolutionStatus;
                  const displayName = getDisplayName(status);
                  const colors = RESOLUTION_COLORS[status];

                  return (
                    <div
                      key={key}
                      className={cn(
                        'rounded-md p-3 transition-all border-l-4',
                        colors.border,
                        'focus-within:ring-2 focus-within:ring-primary/20 focus-within:ring-offset-2 focus-within:ring-offset-background',
                      )}
                    >
                      {/* Single metadata row with badge and micro-subtitle */}
                      <div className="flex items-center gap-3 mb-2.5">
                        <span
                          className={cn(
                            'px-2 py-0.5 rounded-md text-xs font-semibold',
                            colors.bg,
                            colors.text,
                          )}
                        >
                          {displayName}
                        </span>
                        <BodySmall className="text-secondary font-medium">
                          {RESOLUTION_DESCRIPTIONS[status]}
                        </BodySmall>
                      </div>

                      {/* Criteria input */}
                      <div>
                        <Textarea
                          placeholder="Leave blank to use default criteria"
                          value={criteria}
                          onChange={(e) => {
                            updateResolutionStatus(status, e.target.value);
                          }}
                          className={cn(
                            'resize-none bg-background-color border-border/60',
                            'placeholder:text-placeholder',
                            'focus:ring-2 focus:ring-primary/40 focus:ring-offset-0',
                            'focus:shadow-inner',
                          )}
                          rows={3}
                          disabled={isAgentDisabled}
                        />
                      </div>
                    </div>
                  );
                })}
            </div>
          </div>
        </TabsContent>
      </Tabs>
    </TextContainer>
  );
};

export default SessionAnalysisConfiguration;
