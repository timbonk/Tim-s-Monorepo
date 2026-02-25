import { useAtom } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { Label } from '@/components/ui/label';
import { BodySmall } from '@/components/typography/brand';
import { Slider } from '@/components/ui/slider';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Agent, BackgroundSound } from '@/app/(dashboard)/agents/types';
import { cn } from '@/lib/utils';
import { backgroundSoundList } from '@/lists/agents/backgroundSoundList';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

export const BackgroundNoise = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const handleSoundChange = (sound: BackgroundSound) => {
    if (!selectedAgent) return;

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;

      // Create a deep copy to ensure React detects the change
      const newState = {
        ...prevState,
        voice_config: {
          ...(prevState.voice_config || {}), // Handle undefined voice_config
          background_sound_config: {
            ...(prevState.voice_config?.background_sound_config || {
              volume: 1.0,
            }),
            sound,
          },
        },
      } as Agent;
      return newState;
    });
  };

  const handleVolumeChange = (values: number[]) => {
    if (!selectedAgent) return;

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;

      const newState = {
        ...prevState,
        voice_config: {
          ...(prevState.voice_config || {}),
          background_sound_config: {
            ...(prevState.voice_config?.background_sound_config || {
              sound: BackgroundSound.NONE,
            }),
            volume: values[0],
          },
        },
      } as Agent;
      return newState;
    });
  };

  return (
    <div className="space-y-6">
      <div className="w-[25%]">
        <div className="space-y-1">
          <BodySmall isSecondary={isAgentDisabled}>Background noise</BodySmall>
          <Select
            value={
              selectedAgent?.voice_config?.background_sound_config?.sound || BackgroundSound.NONE
            }
            onValueChange={(value) => handleSoundChange(value as BackgroundSound)}
            disabled={isAgentDisabled}
          >
            <SelectTrigger className="rounded-full bg-background-secondary">
              <SelectValue placeholder="Select language" />
            </SelectTrigger>
            <SelectContent>
              {Object.entries(backgroundSoundList).map(([key, label]) => (
                <SelectItem key={key} value={key}>
                  {stringToSentenceCase(label)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>
      <div
        className={cn(
          'space-y-4',
          selectedAgent?.voice_config?.background_sound_config?.sound === BackgroundSound.NONE &&
            'opacity-50 pointer-events-none',
        )}
      >
        <div className="space-y-2">
          <div className="flex justify-between items-center mb-1">
            <Label>Volume</Label>
            <span className="text-sm text-muted-foreground">
              {selectedAgent?.voice_config?.background_sound_config?.volume.toFixed(1)}
            </span>
          </div>
          <Slider
            value={[selectedAgent?.voice_config?.background_sound_config?.volume || 1]}
            min={0.1}
            max={2}
            step={0.1}
            onValueChange={handleVolumeChange}
            className="w-full cursor-pointer"
            disabled={
              selectedAgent?.voice_config?.background_sound_config?.sound ===
                BackgroundSound.NONE || isAgentDisabled
            }
          />
          <p className="text-xs text-muted-foreground mt-1">
            Adjust the background noise volume (0.1 = quieter, 2.0 = louder)
          </p>
        </div>
      </div>
    </div>
  );
};
