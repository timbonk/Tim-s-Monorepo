import { useMemo } from 'react';
import { useAtom } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { Label } from '@/components/ui/label';
import { BodySmall } from '@/components/typography/brand';
import { Switch } from '@/components/ui/switch';
import { Textarea } from '@/components/ui/textarea';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Agent, TranscriptionService } from '@/app/(dashboard)/agents/types';
import { transcriptionProvidersList } from '@/lists/agents/transcriptionProvidersList';
import { cn } from '@/lib/utils';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';
import { useSTTLanguageSupport } from '@/app/(dashboard)/agents/hooks/useSTTLanguageSupport';

export const TranscriptionConfig = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);
  const { filterSupportedProviders, isProviderSupported, isLoaded } = useSTTLanguageSupport();

  // Get the current language from the agent
  const currentLanguage = selectedAgent?.voice_config?.language || 'en-US';

  // Build provider list with support status for current language
  const providersWithSupport = useMemo(() => {
    if (!isLoaded) {
      return transcriptionProvidersList.map((p) => ({ ...p, isUnsupported: false }));
    }

    const supportedServices = filterSupportedProviders(
      currentLanguage,
      transcriptionProvidersList.map((p) => p.value),
    );

    return transcriptionProvidersList.map((p) => ({
      ...p,
      isUnsupported: !supportedServices.includes(p.value),
    }));
  }, [currentLanguage, filterSupportedProviders, isLoaded]);

  // Check if current service is supported for the selected language
  const currentService =
    selectedAgent?.voice_config?.transcription_config?.service || TranscriptionService.DEEPGRAM;
  const isCurrentServiceSupported = isLoaded
    ? isProviderSupported(currentLanguage, currentService)
    : true;

  const handleServiceChange = (service: TranscriptionService) => {
    if (!selectedAgent) return;

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;

      const newState = {
        ...prevState,
        voice_config: {
          ...(prevState.voice_config || {}),
          transcription_config: {
            ...(prevState.voice_config?.transcription_config || {
              smart_format: true,
              zero_data_retention: false,
            }),
            service,
            // Clear prompt if the service doesn't support it
            prompt: !transcriptionProvidersList.find((p) => p.value === service)?.supportsPrompt
              ? undefined
              : prevState.voice_config?.transcription_config?.prompt,
          },
        },
      } as Agent;
      return newState;
    });
  };

  const handleSmartFormatChange = (checked: boolean) => {
    if (!selectedAgent) return;

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;

      const newState = {
        ...prevState,
        voice_config: {
          ...(prevState.voice_config || {}),
          transcription_config: {
            ...(prevState.voice_config?.transcription_config || {
              service: TranscriptionService.DEEPGRAM,
              zero_data_retention: false,
            }),
            smart_format: checked,
          },
        },
      } as Agent;
      return newState;
    });
  };

  const handleZeroDataRetentionChange = (checked: boolean) => {
    if (!selectedAgent) return;

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;

      const newState = {
        ...prevState,
        voice_config: {
          ...(prevState.voice_config || {}),
          transcription_config: {
            ...(prevState.voice_config?.transcription_config || {
              service: TranscriptionService.DEEPGRAM,
              smart_format: true,
            }),
            zero_data_retention: checked,
          },
        },
      } as Agent;
      return newState;
    });
  };

  const handlePromptChange = (prompt: string) => {
    if (!selectedAgent) return;

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;

      const newState = {
        ...prevState,
        voice_config: {
          ...(prevState.voice_config || {}),
          transcription_config: {
            ...(prevState.voice_config?.transcription_config || {
              service: TranscriptionService.DEEPGRAM,
              smart_format: true,
              zero_data_retention: false,
            }),
            prompt: prompt.trim() || undefined,
          },
        },
      } as Agent;
      return newState;
    });
  };

  const currentProvider = transcriptionProvidersList.find((p) => p.value === currentService);
  const supportsPrompt = currentProvider?.supportsPrompt || false;

  return (
    <div className="space-y-6">
      <div className="space-y-4">
        <div>
          <BodySmall isSecondary={isAgentDisabled}>Transcription Provider</BodySmall>
          <BodySmall className="text-gray-500 mb-2">
            Select the speech-to-text service for voice transcription
          </BodySmall>
          {!isCurrentServiceSupported && (
            <BodySmall className="text-amber-500 mb-2">
              The current transcription provider is not supported for the selected language. Please
              select a compatible provider.
            </BodySmall>
          )}
          <Select
            value={currentService}
            onValueChange={(value) => handleServiceChange(value as TranscriptionService)}
            disabled={isAgentDisabled}
          >
            <SelectTrigger
              className={cn(
                'w-[300px] rounded-full bg-background-secondary',
                !isCurrentServiceSupported && 'border-amber-500',
              )}
            >
              <SelectValue placeholder="Select transcription provider" />
            </SelectTrigger>
            <SelectContent>
              {providersWithSupport.map((provider) => (
                <SelectItem
                  key={provider.value}
                  value={provider.value}
                  className={cn(provider.isUnsupported && 'opacity-70')}
                >
                  <div>
                    <div className={cn('font-medium', provider.isUnsupported && 'text-amber-600')}>
                      {provider.label}
                      {provider.isUnsupported && ' ⚠'}
                    </div>
                    <div className="text-xs text-muted-foreground">
                      {provider.isUnsupported
                        ? 'Not supported for selected language'
                        : provider.description}
                    </div>
                  </div>
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <Label>Smart Format</Label>
              <p className="text-xs text-muted-foreground mt-1">
                Automatically format transcriptions with punctuation and capitalization
              </p>
            </div>
            <Switch
              checked={selectedAgent?.voice_config?.transcription_config?.smart_format ?? true}
              onCheckedChange={handleSmartFormatChange}
              disabled={isAgentDisabled}
            />
          </div>

          <div className="flex items-center justify-between">
            <div>
              <Label>Zero Data Retention</Label>
              <p className="text-xs text-muted-foreground mt-1">
                Prevent the transcription provider from storing audio data
              </p>
            </div>
            <Switch
              checked={
                selectedAgent?.voice_config?.transcription_config?.zero_data_retention ?? false
              }
              onCheckedChange={handleZeroDataRetentionChange}
              disabled={isAgentDisabled}
            />
          </div>
        </div>

        {supportsPrompt && (
          <div className={cn('space-y-2', isAgentDisabled && 'opacity-50')}>
            <div>
              <Label>Transcription Prompt</Label>
              <p className="text-xs text-muted-foreground mt-1">
                Optional prompt to guide the transcription model (only for GPT-4o models)
              </p>
            </div>
            <Textarea
              value={selectedAgent?.voice_config?.transcription_config?.prompt || ''}
              onChange={(e) => handlePromptChange(e.target.value)}
              placeholder="e.g., 'The transcript is about customer support for an e-commerce platform...'"
              className="min-h-[80px] bg-background-secondary"
              disabled={isAgentDisabled}
            />
          </div>
        )}
      </div>
    </div>
  );
};
