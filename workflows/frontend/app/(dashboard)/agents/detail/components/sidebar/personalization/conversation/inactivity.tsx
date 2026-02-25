import { useAtom } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { InactivitySettings } from '../personality/inactivity-settings';

export const Inactivity = () => {
  const [selectedAgent] = useAtom(selectedAgentAtom);

  return <div>{selectedAgent?.inactivity_config && <InactivitySettings />}</div>;
};
