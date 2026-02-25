import { InitialSpeaker } from './initial-speaker';
import { DelaySelector } from './delay-selector';
import { LanguageSelector } from './language-selector';
import { LLMModelSelector } from './llm-model-selector';
import { AgentType, Channel } from '@/app/(dashboard)/agents/types';
import { useAtomValue } from 'jotai';
import { isDevModeAtom, selectedAgentAtom, selectedChannelAtom } from '@/jotai/agents';
import { Heading5 } from '@/components/typography/brand';
import { TextContainer } from '@/components/containers/TextContainer';

export const GeneralSettings = () => {
  const isDevMode = useAtomValue(isDevModeAtom);
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const channel = useAtomValue(selectedChannelAtom);

  if (!selectedAgent) return null;

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5 subheader={'Configure how your agent behaves'} isBorder={true}>
        Personality
      </Heading5>
      <div className="grid grid-cols-4 gap-8">
        {(selectedAgent.agent_type === AgentType.VOICE ||
          (selectedAgent.agent_type === AgentType.MULTI_MODAL && channel === Channel.VOICE)) && (
          <LanguageSelector />
        )}
        <InitialSpeaker />
      </div>
      {(selectedAgent.agent_type === AgentType.CHAT ||
        (selectedAgent.agent_type === AgentType.MULTI_MODAL && channel === Channel.CHAT)) && (
        <div className="grid-cols-2 gap-8 flex">
          <div className="col-span-2">
            <DelaySelector />
          </div>
        </div>
      )}

      {/* LLM Model Selector */}
      {isDevMode && (
        <div className="col-span-2">
          <LLMModelSelector />
        </div>
      )}
    </TextContainer>
  );
};
