import { useAtom, useAtomValue } from 'jotai';
import { selectedAgentAtom, selectedChannelAtom, isDevModeAtom } from '@/jotai/agents';
import { LanguageSelector } from '../personality/language-selector';
import { Agent, AgentType, Channel } from '@/app/(dashboard)/agents/types';
import { useMemo, useState } from 'react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { BodySmall } from '@/components/typography/brand';
import { Label } from '@/components/ui/label';
import { Slider } from '@/components/ui/slider';
import { X, Plus } from 'lucide-react';
import { cn } from '@/lib/utils';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

const BoostedWords = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentLocked = useIsAgentLocked(selectedAgent);
  const isAgentDisabled = isAgentLocked;

  const [newWord, setNewWord] = useState('');

  if (!selectedAgent) return null;

  const boostedWords = selectedAgent.boosted_words || [];

  const handleAddWord = () => {
    if (!newWord.trim()) return;

    setSelectedAgent((prevState: Agent | null) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        boosted_words: [...(prevState.boosted_words || []), newWord.trim()],
      } as Agent;
    });

    setNewWord('');
  };

  const handleRemoveWord = (wordToRemove: string) => {
    setSelectedAgent((prevState: Agent | null) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        boosted_words: (prevState.boosted_words || []).filter((word) => word !== wordToRemove),
      } as Agent;
    });
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      handleAddWord();
    }
  };

  return (
    <div className="space-y-1">
      <div>
        <BodySmall isSecondary={isAgentDisabled}>Boosted Words</BodySmall>
        <BodySmall className="text-gray-500">
          Words that your agent will prioritize understanding during conversations.
        </BodySmall>
      </div>
      <div className="flex flex-wrap gap-2">
        {boostedWords.map((word) => (
          <Badge
            key={word}
            className={cn(
              'bg-background-secondary rounded-md px-3 py-1.5 text-sm font-normal flex items-center gap-1 border border-border',
              isAgentDisabled ? 'text-secondary' : 'text-foreground hover:bg-neutral-600',
            )}
          >
            {word}
            <button
              onClick={() => handleRemoveWord(word)}
              className="text-muted-foreground hover:text-foreground focus:outline-none"
              aria-label={`Remove ${word}`}
              disabled={isAgentDisabled}
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </Badge>
        ))}
      </div>
      <div className="flex items-center gap-2 mt-2">
        <Input
          value={newWord}
          onChange={(e) => setNewWord(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Add a boosted word"
          className="h-10 rounded-md bg-background-secondary border-border"
          disabled={isAgentDisabled}
        />
        <Button
          onClick={handleAddWord}
          disabled={!newWord.trim() || isAgentDisabled}
          className="h-10 px-4 whitespace-nowrap"
        >
          <Plus className="h-4 w-4 mr-1" /> Add
        </Button>
      </div>
    </div>
  );
};

export const SpeechTab = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const channel = useAtomValue(selectedChannelAtom);
  const isDevMode = useAtomValue(isDevModeAtom);

  const isVoice =
    selectedAgent?.agent_type === AgentType.VOICE ||
    (selectedAgent?.agent_type === AgentType.MULTI_MODAL && channel === Channel.VOICE);

  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const minSilence = selectedAgent?.voice_config?.min_silence_duration ?? 0.4;

  const handleMinSilenceChange = (value: number) => {
    setSelectedAgent((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        voice_config: {
          ...(prev.voice_config || {}),
          min_silence_duration: value,
        },
      } as Agent;
    });
  };

  return (
    <div className="space-y-6">
      <LanguageSelector />

      {isVoice && <BoostedWords />}

      {isVoice && isDevMode && (
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <Label>Turn detection</Label>
              <p className="text-xs text-muted-foreground mt-1">
                Minimum silence to detect end of user speech (seconds)
              </p>
            </div>
            <span className="text-sm text-muted-foreground">{minSilence.toFixed(1)}s</span>
          </div>
          <Slider
            value={[minSilence]}
            onValueChange={(v) => handleMinSilenceChange(Number(v[0]))}
            min={0.1}
            max={2.0}
            step={0.1}
            className="w-full cursor-pointer"
            disabled={isAgentDisabled}
          />
          <div className="flex justify-between text-xs text-gray-500">
            <span>0.1s</span>
            <span>2.0s</span>
          </div>
        </div>
      )}
    </div>
  );
};
