import { useState, useEffect } from 'react';
import { useAtom, useAtomValue } from 'jotai';
import {
  activeFileAtom,
  isDevModeAtom,
  selectedAgentAtom,
  selectedChannelAtom,
} from '@/jotai/agents';
import { TextContainer } from '@/components/containers/TextContainer';
import { Heading5 } from '@/components/typography/brand';
import { AgentType, AgentDetailFileSection, Channel } from '@/app/(dashboard)/agents/types';
import { TabOption } from '@/components/navigation/tabs/PageSectionTab';
import { Hangups } from './conversation/hangups';
import { Transfers } from './conversation/transfers';
import { BackgroundNoise } from './conversation/background-noise';
import { TranscriptionConfig } from './conversation/transcription-config';
import { Inactivity } from './conversation/inactivity';
import { SpeechTab } from './conversation/speech';
import { WelcomeMessagesEditor } from './personality/welcome-msg-editor';
import { VoicemailConfigComponent } from './conversation/voicemail-config';
import { DWRConfigComponent } from './conversation/dwr-config';
import {
  MessageSquare,
  PhoneForwarded,
  Clock,
  PhoneOff,
  Mic,
  Volume2,
  FileText,
  Voicemail as VoicemailIcon,
  CheckSquare,
} from 'lucide-react';

export const ConversationConfig = () => {
  const [activeTab, setActiveTab] = useState<string>(AgentDetailFileSection.WELCOME_MESSAGES);
  const [activeFile, setActiveFile] = useAtom(activeFileAtom);
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isDevMode = useAtomValue(isDevModeAtom);
  const channel = useAtomValue(selectedChannelAtom);
  const isVoiceAgent = channel === Channel.VOICE;

  useEffect(() => {
    if (activeFile.section.trim()) {
      setActiveTab(activeFile.section);
      setActiveFile((prevState) => ({ ...prevState, section: '' }));
    }
  }, [activeFile.section]);

  const tabOptions: TabOption[] = [
    {
      id: AgentDetailFileSection.WELCOME_MESSAGES,
      label: 'Welcome messaging',
      icon: <MessageSquare className="h-3 w-3" />,
    },
    ...(isVoiceAgent
      ? [
          {
            id: AgentDetailFileSection.HUMAN_TRANSFER_CONFIG,
            label: 'Transfers',
            icon: <PhoneForwarded className="h-3 w-3" />,
          },
        ]
      : []),
    {
      id: AgentDetailFileSection.INACTIVITY_CONFIG,
      label: 'Inactivity',
      icon: <Clock className="h-3 w-3" />,
    },
    {
      id: AgentDetailFileSection.CLOSE_TICKET_CONFIG,
      label: `${isVoiceAgent ? 'Voice' : 'Chat'} hangups`,
      icon: <PhoneOff className="h-3 w-3" />,
    },
    {
      id: AgentDetailFileSection.SPEECH,
      label: `${isVoiceAgent ? 'Speech' : 'Language'}`,
      icon: <Mic className="h-3 w-3" />,
    },
    ...(isVoiceAgent && isDevMode
      ? [
          {
            id: AgentDetailFileSection.BACKGROUND_NOISE,
            label: 'Background noise',
            icon: <Volume2 className="h-3 w-3" />,
          },
          {
            id: AgentDetailFileSection.TRANSCRIPTION,
            label: 'Transcription',
            icon: <FileText className="h-3 w-3" />,
          },
        ]
      : []),
    ...(isVoiceAgent
      ? [
          {
            id: AgentDetailFileSection.VOICEMAIL_CONFIG,
            label: 'Voicemail',
            icon: <VoicemailIcon className="h-3 w-3" />,
          },
        ]
      : []),
    ...(isVoiceAgent
      ? [
          {
            id: AgentDetailFileSection.DWR_CONFIG,
            label: 'DWR',
            icon: <CheckSquare className="h-3 w-3" />,
          },
        ]
      : []),
  ];

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5
        isBorder={false}
        subheader={
          isVoiceAgent
            ? 'Handle welcome messages, transfers, inactivity, hangups, and general speech'
            : 'Handle welcome messages, inactivity, hangups, and language'
        }
        isPageSectionTab={true}
        tabOptions={tabOptions}
        activeTab={activeTab}
        onTabChange={setActiveTab}
      >
        Conversation configuration
      </Heading5>

      {/* Render content based on active tab */}

      {activeTab === AgentDetailFileSection.WELCOME_MESSAGES && <WelcomeMessagesEditor />}
      {activeTab === AgentDetailFileSection.HUMAN_TRANSFER_CONFIG && isVoiceAgent && <Transfers />}
      {activeTab === AgentDetailFileSection.INACTIVITY_CONFIG && <Inactivity />}
      {activeTab === AgentDetailFileSection.CLOSE_TICKET_CONFIG && <Hangups />}
      {activeTab === AgentDetailFileSection.SPEECH && <SpeechTab />}
      {activeTab === AgentDetailFileSection.BACKGROUND_NOISE && isVoiceAgent && isDevMode && (
        <BackgroundNoise />
      )}
      {activeTab === AgentDetailFileSection.TRANSCRIPTION && isVoiceAgent && isDevMode && (
        <TranscriptionConfig />
      )}
      {activeTab === AgentDetailFileSection.VOICEMAIL_CONFIG && isVoiceAgent && (
        <VoicemailConfigComponent />
      )}
      {activeTab === AgentDetailFileSection.DWR_CONFIG && isVoiceAgent && <DWRConfigComponent />}
    </TextContainer>
  );
};
