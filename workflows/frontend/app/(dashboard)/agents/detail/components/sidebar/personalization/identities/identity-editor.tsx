import {
  Identity,
  VoiceProvider,
  VoiceSettings,
  AgentType,
  Gender,
  AgentVoice,
  VoiceName,
  VoiceId,
  VoiceSpeed,
  Channel,
} from '@/app/(dashboard)/agents/types';
import { Slider } from '@/components/ui/slider';
import { isDevModeAtom, selectedAgentAtom, selectedChannelAtom } from '@/jotai/agents';
import { useAtomValue } from 'jotai';
import { StackedInputs, StackedInputItem } from '@/components/inputs/StackedInputs';
import { BodySmall } from '@/components/typography/brand';
import { cn } from '@/lib/utils';
import { TimezoneSelector } from './timezone-selector';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { useState, useRef, useEffect, useMemo } from 'react';
import { useGetAgentVoices } from '@/app/(dashboard)/agents/page.state';
import FilterDropdown from '@/components/ui/FilterDropdown';
import { agentGendersList } from '@/lists/agents/agentGendersList';
import { DynamicTable } from '@/components/tables/DynamicTable';
import { TicketCell } from '@/app/(dashboard)/tickets/components/tickets-table/components/ticket-cell';
import { SearchBar } from '@/app/(dashboard)/tickets/components/SearchBar';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import {
  agentVoiceModelOptionsByProvider,
  DEFAULT_VOICE_MODEL_OPTION,
} from '@/lists/agents/agentVoiceModelOptionsList';

interface IdentityEditorProps {
  identities: Identity[];
  identity: Identity;
  index: number;
  onUpdate: (index: number, identity: Identity) => void;
  onDelete: (index: number) => void;
  onAdd: () => void;
  isLast: boolean;
}

export const IdentityEditor = ({
  identities,
  identity,
  index,
  onUpdate,
  onDelete,
  onAdd,
  isLast,
}: IdentityEditorProps) => {
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const channel = useAtomValue(selectedChannelAtom);
  const isDevMode = useAtomValue(isDevModeAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const [isEditVoiceModalOpen, setIsEditVoiceModalOpen] = useState<boolean>(false);
  const [selectedGender, setSelectedGender] = useState<Gender | null>(
    identity.gender || Gender.FEMALE,
  );
  const [playingVoiceId, setPlayingVoiceId] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [openDropdown, setOpenDropdown] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');

  const voicesFilter = useMemo(() => ({ gender: selectedGender }), [selectedGender]);
  const { data: voices } = useGetAgentVoices(voicesFilter);

  // Cast the voices array to the correct type to fix the filter method errors
  const typedVoices = voices as AgentVoice[] | undefined;

  // Transform the voice data to include the play_button field needed for the table
  const tableVoicesData =
    typedVoices?.map((voice) => ({
      ...voice,
      audio_button: voice.id, // Use ID as a placeholder, the actual button will be rendered by the custom cell component
    })) || [];

  // Filter voices by name based on search query
  const filteredVoicesData = searchQuery
    ? tableVoicesData.filter((voice) =>
        voice.name.toLowerCase().includes(searchQuery.toLowerCase()),
      )
    : tableVoicesData;

  const agentType = selectedAgent?.agent_type;

  const handleUpdate = (field: keyof Identity, value: any) => {
    onUpdate(index, { ...identity, [field]: value });
  };

  const handleVoiceSettingsUpdate = (field: keyof VoiceSettings, value: any) => {
    const currentSettings = identity.voice_settings || {
      voice_provider: VoiceProvider.ELEVENLABS,
      voice_id: VoiceId.MARISSA,
      voice_speed: VoiceSpeed.MARISSA,
    };
    handleUpdate('voice_settings', { ...currentSettings, [field]: value });
  };

  const handleSelectVoice = (voice: AgentVoice) => {
    // Create updated voice settings
    const updatedVoiceSettings: VoiceSettings = {
      ...(identity.voice_settings || {
        voice_provider: VoiceProvider.ELEVENLABS,
        voice_id: VoiceId.MARISSA,
        voice_speed: VoiceSpeed.MARISSA,
        voice_name: VoiceName.MARISSA,
      }),
      voice_provider: voice.provider as VoiceProvider,
      voice_id: voice.provider_voice_id,
      voice_name: voice.name,
    };

    // Update all properties at once to avoid race conditions
    const updatedIdentity: Identity = {
      ...identity,
      voice_settings: updatedVoiceSettings,
    };
    const previousProvider = identity.voice_settings?.voice_provider;
    if (previousProvider && previousProvider !== updatedVoiceSettings.voice_provider) {
      updatedIdentity.voice_model = null;
    }

    // Add gender update if applicable
    if (voice.gender) {
      updatedIdentity.gender = voice.gender as Gender;
    }

    // Single update call with all changes
    onUpdate(index, updatedIdentity);
    setIsEditVoiceModalOpen(false);
  };

  const handlePlayPause = (voiceId: string, audioUrl: string) => {
    if (playingVoiceId === voiceId) {
      // Currently playing this voice, so pause it
      if (audioRef.current) {
        audioRef.current.pause();
        setPlayingVoiceId(null);
      }
    } else {
      // Stop current playing audio if any
      if (audioRef.current) {
        audioRef.current.pause();
      }

      // Play the new audio
      audioRef.current = new Audio(audioUrl);
      audioRef.current.onended = () => setPlayingVoiceId(null);
      audioRef.current.play().catch((e) => console.error('Error playing audio:', e));
      setPlayingVoiceId(voiceId);
    }
  };

  useEffect(() => {
    return () => {
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current = null;
      }
      setPlayingVoiceId(null);
    };
  }, []);

  const showVoiceConfig =
    agentType === AgentType.VOICE ||
    (agentType === AgentType.MULTI_MODAL && channel === Channel.VOICE);

  // Convert identity to StackedInputItem format
  const isVoiceChannel =
    agentType === AgentType.VOICE ||
    (agentType === AgentType.MULTI_MODAL && channel === Channel.VOICE);
  const currentVoiceName = identity.voice_settings?.voice_name || (isVoiceChannel ? 'Unknown' : '');
  const nameItem: StackedInputItem = {
    primaryValue: identity.agent_name || '',
    secondaryValue: isVoiceChannel ? `Current voice: ${currentVoiceName}` : '',
  };

  const handleNameChange = (itemIndex: number, field: string, value: string | number) => {
    if (field === 'primaryValue') {
      handleUpdate('agent_name', String(value));
    } else if (field === 'secondaryValue') {
      handleUpdate('gender', String(value));
    }
  };

  const handleItemClick = (itemIndex: number, field: string) => {
    if (field === 'secondaryValue') {
      setIsEditVoiceModalOpen(true);
    }
  };

  const handleDropdownOpen = (dropdownName: string) => {
    setOpenDropdown(dropdownName);
  };

  const handleDropdownClose = () => {
    setOpenDropdown(null);
  };

  const handleGenderToggle = (gender: string) => {
    // Set the selected gender and update filter
    setSelectedGender(gender as Gender);
  };

  // Update the selected gender when identity changes
  useEffect(() => {
    setSelectedGender(identity.gender || Gender.FEMALE);
  }, [identity.gender]);

  const renderAdditionalInputs = (item: StackedInputItem, itemIndex: number) => {
    if (!showVoiceConfig) return null;
    const selectedVoiceProvider =
      identity.voice_settings?.voice_provider || VoiceProvider.ELEVENLABS;
    const voiceModelOptions = agentVoiceModelOptionsByProvider[selectedVoiceProvider] || [];
    const isSelectedVoiceModelValid = Boolean(
      identity.voice_model &&
      voiceModelOptions.some((option) => option.value === identity.voice_model),
    );
    const selectedVoiceModel = isSelectedVoiceModelValid
      ? String(identity.voice_model)
      : DEFAULT_VOICE_MODEL_OPTION;

    return (
      <div className={cn('space-y-4', !isLast && 'border-b pb-8')}>
        <TimezoneSelector
          value={identity.timezone || ''}
          onChange={(value) => handleUpdate('timezone', value)}
        />
        <div className="space-y-1 w-full">
          <div className="flex justify-between items-center mb-1">
            <BodySmall isSecondary={isAgentDisabled}>Voice Speed</BodySmall>
            <BodySmall isSecondary={isAgentDisabled}>
              {identity.voice_settings?.voice_speed?.toFixed(1) || '1.0'}
            </BodySmall>
          </div>
          <Slider
            value={[identity.voice_settings?.voice_speed || 1.0]}
            min={0}
            max={2}
            step={0.1}
            onValueChange={(values) => handleVoiceSettingsUpdate('voice_speed', values[0])}
            className="w-full cursor-pointer"
            disabled={isAgentDisabled}
          />
          <BodySmall className="mt-1" isSecondary={isAgentDisabled}>
            Adjust the speaking speed (0.0 = slowest, 2.0 = fastest)
          </BodySmall>
        </div>
        {isDevMode && (
          <div className="space-y-1 w-full">
            <BodySmall isSecondary={isAgentDisabled}>Voice Model (Dev Mode)</BodySmall>
            <Select
              value={selectedVoiceModel}
              onValueChange={(value) =>
                handleUpdate('voice_model', value === DEFAULT_VOICE_MODEL_OPTION ? null : value)
              }
              disabled={isAgentDisabled}
            >
              <SelectTrigger className="w-full">
                <SelectValue placeholder="Default" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={DEFAULT_VOICE_MODEL_OPTION}>Default</SelectItem>
                {voiceModelOptions.map((option) => (
                  <SelectItem key={option.value} value={option.value}>
                    {option.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <BodySmall className="mt-1" isSecondary={isAgentDisabled}>
              Default uses provider-level model resolution.
            </BodySmall>
          </div>
        )}
      </div>
    );
  };

  // Render the header section with search
  const renderHeaderSection = () => {
    return (
      <div>
        <div className="flex justify-between items-center mt-4 mb-2">
          <div className="min-w-[300px] max-w-[300px]">
            <SearchBar
              value={searchQuery}
              onChange={handleSearchChange}
              onSearch={() => {}}
              placeholder={'Search voices...'}
            />
          </div>
          <div className="flex items-center">
            <FilterDropdown
              label="Gender"
              options={agentGendersList}
              selectedOptions={[selectedGender || '']}
              onOptionToggle={handleGenderToggle}
              allowMultiple={false}
              selectAllOption={false}
              openDropdown={openDropdown}
              handleDropdownOpen={handleDropdownOpen}
              handleDropdownClose={handleDropdownClose}
              showSelectedValue={true}
              triggerClassName="px-3"
              showSearch={false}
              loading={false}
            />
          </div>
        </div>
      </div>
    );
  };

  // Handle search
  const handleSearchChange = (value: string) => {
    setSearchQuery(value);
  };

  return (
    <div>
      <div className="space-y-4">
        <StackedInputs
          items={[nameItem]}
          onItemChange={handleNameChange}
          onItemClick={handleItemClick}
          onItemRemove={() => onDelete(index)}
          onItemAdd={identities?.length - 1 === index ? onAdd : null}
          primaryLabel="Identity name"
          primaryPlaceholder={`E.g. ${VoiceName.MARISSA}`}
          disableFirstRemoveButton={true}
          secondaryWidth="w-[40%]"
          secondaryInputType={
            selectedAgent?.agent_type === AgentType.VOICE ||
            (selectedAgent?.agent_type === AgentType.MULTI_MODAL && channel === Channel.VOICE)
              ? 'button'
              : 'none'
          }
          secondaryInputTypeVariant="default"
          secondaryLabel="Voice"
          disableAddButton={nameItem.primaryValue.trim() === '' || identities?.length - 1 !== index}
          forceEnableRemoveButton={identities?.length > 1}
          renderAdditionalInputs={
            selectedAgent?.agent_type === AgentType.VOICE ||
            (selectedAgent?.agent_type === AgentType.MULTI_MODAL && channel === Channel.VOICE)
              ? renderAdditionalInputs
              : null
          }
          disabled={isAgentDisabled}
        />
      </div>
      <Dialog open={isEditVoiceModalOpen} onOpenChange={setIsEditVoiceModalOpen}>
        <DialogContent className="max-w-[80vw] h-[80vh] flex flex-col">
          <DialogHeader className="flex flex-row gap-4 items-center">
            <DialogTitle className="text-xl font-bold">Select a voice</DialogTitle>
          </DialogHeader>

          <div className="flex flex-col mt-4 h-[100vh]">
            <DynamicTable
              data={filteredVoicesData}
              columns={[
                { key: 'audio_button', width: '30px', isHidden: true },
                { key: 'name', header: 'Voice' },
                { key: 'description' },
              ]}
              copyableColumns={['provider_voice_id']}
              headerSection={renderHeaderSection()}
              CellComponent={(props) => (
                <TicketCell
                  {...props}
                  onPlayPause={(voiceId, _) => {
                    // Find the voice data from the ID to get the audio URL
                    const voiceData = tableVoicesData.find((v) => v.id === voiceId);
                    if (voiceData) {
                      handlePlayPause(voiceId, voiceData.sample_audio_presigned_url);
                    }
                  }}
                  playingId={playingVoiceId}
                  isPrimaryColumn={props.cellKey === 'name'} // Make the voice name stand out with primary styling
                />
              )}
              onRowClick={(voice) => handleSelectVoice(voice as AgentVoice)}
              isLoading={!typedVoices}
              emptyState={{
                header: 'No voices found',
                description:
                  'Try selecting a different gender filter and updating your search keywords',
              }}
              primaryColumns={['name']}
            />
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
};
