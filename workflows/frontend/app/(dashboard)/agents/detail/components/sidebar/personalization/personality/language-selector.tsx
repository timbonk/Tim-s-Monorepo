import { Agent } from '@/app/(dashboard)/agents/types';
import { Language } from '@/app/(dashboard)/agents/types';
import { BodySmall } from '@/components/typography/brand';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { selectedAgentAtom } from '@/jotai/agents';
import { languageOptionsList } from '@/lists/agents/languageOptionsList';
import { useAtom } from 'jotai';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

export const LanguageSelector = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const handleLanguageChange = (language: Language) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        voice_config: {
          ...prevState.voice_config,
          language,
        },
      } as Agent;
    });
  };

  return (
    <div className="space-y-1">
      <BodySmall isSecondary={isAgentDisabled}>Language</BodySmall>
      <Select
        value={selectedAgent?.voice_config?.language || Language.EN_US}
        onValueChange={(value) => handleLanguageChange(value as Language)}
        disabled={isAgentDisabled}
      >
        <SelectTrigger className="rounded-full bg-background-secondary">
          <SelectValue placeholder="Select language" />
        </SelectTrigger>
        <SelectContent>
          {Object.entries(languageOptionsList).map(([key, label]) => (
            <SelectItem key={key} value={key}>
              {label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
};
