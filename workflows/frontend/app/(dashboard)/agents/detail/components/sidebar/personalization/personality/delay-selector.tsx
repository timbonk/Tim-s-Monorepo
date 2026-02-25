import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { minDelayAfterMessageList } from '@/lists/agents/minDelayAfterMessageList';
import { selectedAgentAtom } from '@/jotai/agents';
import { useAtom } from 'jotai';

export const DelaySelector = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);

  function updateMinDelay(delay: number) {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        min_delay_after_user: delay,
      };
    });
  }

  function updateMinAgentDelay(delay: number) {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        min_delay_after_agent: delay,
      };
    });
  }

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-8">
        <div className="space-y-2">
          <span className="text-sm text-muted-foreground">Minimum delay after user message:</span>
          <Select
            value={selectedAgent?.min_delay_after_user?.toString()}
            onValueChange={(value) => updateMinDelay(Number(value))}
          >
            <SelectTrigger>
              <SelectValue placeholder="Select min delay" />
            </SelectTrigger>
            <SelectContent>
              {minDelayAfterMessageList.map((seconds) => (
                <SelectItem key={seconds} value={seconds.toString()}>
                  {seconds} {seconds === 1 ? 'second' : 'seconds'}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="space-y-2">
          <span className="text-sm text-muted-foreground">
            Minimum delay between agent messages:
          </span>
          <Select
            value={selectedAgent?.min_delay_after_agent?.toString()}
            onValueChange={(value) => updateMinAgentDelay(Number(value))}
          >
            <SelectTrigger>
              <SelectValue placeholder="Select min delay" />
            </SelectTrigger>
            <SelectContent>
              {minDelayAfterMessageList.map((seconds) => (
                <SelectItem key={seconds} value={seconds.toString()}>
                  {seconds} {seconds === 1 ? 'second' : 'seconds'}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>
    </div>
  );
};
