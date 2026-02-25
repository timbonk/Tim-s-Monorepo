'use client';

import { CountryCodes, MobileNumber, Providers } from '../../types';
import { AgentTemplate } from '@/app/(dashboard)/agents/types';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { useAtomValue } from 'jotai';
import { useState, useCallback, useEffect } from 'react';
import { toast } from 'sonner';
import { useCreateMobileNumber, useAvailableNumbers, useAgentVersions } from '../../page.state';
import { AgentSelector } from './../selectors/AgentSelector';
import { CountryCodeSelector } from './../selectors/CountryCodeSelector';
import { PhoneNumberSelector } from './../selectors/PhoneNumberSelector';
import { ProviderSelector } from './../selectors/ProviderSelector';
import { formatPhoneNumber } from '@/lib/formatters/formatPhoneNumber';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { VersionSelector, VersionSelectionMode } from '../selectors/VersionSelector';
import CodeEditor from '@/components/inputs/CodeEditor';
import { BodySmall } from '@/components/typography/brand';
import {
  DEFAULT_INITIALIZATION_VALUES_DESCRIPTION,
  DEFAULT_INITIALIZATION_VALUES_HEADER,
} from '../../constants';
import { DescriptionInput } from '../DescriptionInput';

// Types for component props
interface CreateNumberDialogProps {
  isOpen: boolean;
  onClose: () => void;
  agents: AgentTemplate[];
  onSuccess: (mobileNumber: MobileNumber) => void;
  usedAgentIds?: string[];
}

interface SelectedConfigurationProps {
  phoneNumber?: string;
  agent?: AgentTemplate;
  provider?: Providers;
  formatPhoneNumber: (number: string) => string;
}

// Selected Configuration Component
const SelectedConfiguration = ({
  phoneNumber,
  agent,
  provider,
  formatPhoneNumber,
}: SelectedConfigurationProps) => {
  if (!phoneNumber && !agent) return null;

  return (
    <div className="rounded-lg border p-4 space-y-3 bg-muted/50">
      <h3 className="font-medium">Selected configuration</h3>
      {phoneNumber && <div className="text-sm">Number: {formatPhoneNumber(phoneNumber)}</div>}
      {provider && (
        <div className="text-sm">
          Provider: {provider === Providers.TWILIO ? 'Twilio' : 'Telnyx'}
        </div>
      )}
      {agent && <div className="text-sm">Voice Agent: {agent.name}</div>}
    </div>
  );
};

// Main Dialog Component
const CreateNumberDialog = ({
  isOpen,
  onClose,
  agents,
  onSuccess,
  usedAgentIds,
}: CreateNumberDialogProps) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [selectedPhoneNumber, setSelectedPhoneNumber] = useState<string>();
  const [selectedAgent, setSelectedAgent] = useState<AgentTemplate>();
  const [selectedProvider, setSelectedProvider] = useState<Providers>();
  const [selectedCountryCode, setSelectedCountryCode] = useState<CountryCodes>();
  const [versionMode, setVersionMode] = useState<VersionSelectionMode>('live');
  const [selectedVersionId, setSelectedVersionId] = useState<string | undefined>();
  const [defaultsText, setDefaultsText] = useState<string>('{\n  \n}');
  const [description, setDescription] = useState<string>('');

  const isMember = useIsMemberRole();
  const { mutateAsync: createNumber, isPending: isCreating } = useCreateMobileNumber();

  // Replace fetchAvailableNumbers with React Query hook
  const { data: availableNumbersResponse, isLoading } = useAvailableNumbers({
    countryCode: selectedCountryCode,
    provider: selectedProvider,
  });

  const { data: versionsResponse } = useAgentVersions(selectedAgent?.id);
  const versions = versionsResponse?.agents || [];

  // Handle form submission
  const handleSubmit = useCallback(async () => {
    if (
      !selectedPhoneNumber ||
      !accessToken ||
      !selectedProvider ||
      !selectedCountryCode ||
      !selectedAgent
    ) {
      toast.error('Please select a phone number and agent version');
      return;
    }

    try {
      // Parse defaults JSON if provided
      let defaults: Record<string, any> | undefined = undefined;
      const trimmed = (defaultsText || '').trim();
      if (trimmed.length > 0) {
        try {
          const parsed = JSON.parse(trimmed);
          if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
            defaults = parsed;
          } else {
            toast.error('Default initialization values must be a JSON object');
            return;
          }
        } catch (e) {
          toast.error('Invalid JSON for default initialization values');
          return;
        }
      }
      const mobileNumber = await createNumber({
        phoneNumber: selectedPhoneNumber,
        agentTemplateId: selectedAgent.id,
        agentName: selectedAgent.name,
        provider: selectedProvider,
        countryCode: selectedCountryCode,
        agentId: versionMode === 'version' ? selectedVersionId : undefined,
        defaultInitializationValues: defaults,
        description: description || undefined,
      });
      toast.success('Mobile number added successfully');
      onSuccess(mobileNumber);
      handleClose();
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Failed to add mobile number';
      toast.error(errorMessage);
    }
  }, [
    selectedPhoneNumber,
    selectedAgent,
    selectedProvider,
    selectedCountryCode,
    versionMode,
    selectedVersionId,
    accessToken,
    createNumber,
    onSuccess,
    defaultsText,
    description,
  ]);

  // Reset state and close dialog
  const handleClose = useCallback(() => {
    setSelectedPhoneNumber(undefined);
    setSelectedAgent(undefined);
    setSelectedProvider(undefined);
    setSelectedCountryCode(undefined);
    setDefaultsText('{\n  \n}');
    setDescription('');
    onClose();
  }, [onClose]);

  useEffect(() => {
    if (availableNumbersResponse?.numbers?.length ?? 0 > 0) {
      setSelectedPhoneNumber(availableNumbersResponse?.numbers[0]);
    }
  }, [selectedCountryCode, selectedProvider, JSON.stringify(availableNumbersResponse?.numbers)]);

  useEffect(() => {
    if (selectedProvider === Providers.TELNYX) {
      setSelectedCountryCode(CountryCodes.US);
    }
  }, [selectedProvider]);

  return (
    <Dialog open={isOpen} onOpenChange={handleClose}>
      <DialogContent className="sm:max-w-[525px] max-h-[90vh] flex flex-col">
        <DialogHeader className="border-b pb-4">
          <DialogTitle className="text-xl">Add a new phone number</DialogTitle>
        </DialogHeader>
        <div
          className="space-y-6 py-6 flex-1 overflow-y-auto"
          style={{ msOverflowStyle: 'none', scrollbarWidth: 'none' }}
        >
          <ProviderSelector selectedProvider={selectedProvider} onSelect={setSelectedProvider} />

          {selectedProvider && (
            <CountryCodeSelector
              selectedCountryCode={selectedCountryCode}
              onSelect={setSelectedCountryCode}
              provider={selectedProvider}
            />
          )}

          {selectedCountryCode && (
            <PhoneNumberSelector
              selectedPhoneNumber={selectedPhoneNumber}
              availableNumbers={availableNumbersResponse?.numbers || []}
              isLoading={isLoading}
              onSelect={setSelectedPhoneNumber}
              formatPhoneNumber={formatPhoneNumber}
            />
          )}

          {selectedPhoneNumber && (
            <AgentSelector
              agents={agents}
              selectedAgent={selectedAgent}
              onSelect={(agent) => {
                setSelectedAgent(agent);
                setVersionMode('live');
                setSelectedVersionId(undefined);
              }}
            />
          )}

          {selectedPhoneNumber && selectedAgent && (
            <VersionSelector
              versions={versions}
              selectedMode={versionMode}
              selectedVersionId={selectedVersionId}
              onSelect={(mode, versionId) => {
                setVersionMode(mode);
                setSelectedVersionId(versionId);
              }}
            />
          )}

          {selectedPhoneNumber && selectedAgent && selectedProvider && (
            <DescriptionInput value={description} onChange={setDescription} />
          )}

          {selectedPhoneNumber && selectedAgent && selectedProvider && (
            <SelectedConfiguration
              phoneNumber={selectedPhoneNumber}
              agent={selectedAgent}
              provider={selectedProvider}
              formatPhoneNumber={formatPhoneNumber}
            />
          )}

          {selectedPhoneNumber && selectedAgent && selectedProvider && (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <div className="space-y-1">
                  <h3 className="font-medium">{DEFAULT_INITIALIZATION_VALUES_HEADER}</h3>
                  <BodySmall isSecondary={true}>
                    {DEFAULT_INITIALIZATION_VALUES_DESCRIPTION}
                  </BodySmall>
                </div>
              </div>
              <div className="h-[220px]">
                <CodeEditor
                  value={defaultsText}
                  onChange={setDefaultsText}
                  language="json"
                  className="h-full"
                  placeholder={'{\n  "customer_name": "John Doe"\n}'}
                />
              </div>
            </div>
          )}
        </div>
        <DialogFooter className="border-t pt-4">
          <Button variant="outline" onClick={handleClose}>
            Cancel
          </Button>
          <Button
            onClick={handleSubmit}
            disabled={
              isMember ||
              !selectedPhoneNumber ||
              isLoading ||
              isCreating ||
              !selectedAgent ||
              !selectedProvider
            }
          >
            {isCreating ? 'Creating...' : 'Create Number'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default CreateNumberDialog;
