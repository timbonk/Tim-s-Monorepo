import { CreateAgentModal } from './agent-table/components/create-agent-modal';
import Link from 'next/link';

export const AgentHeader = ({ showButton }: { showButton: boolean }) => {
  return (
    <div className="flex justify-between items-center">
      <Link href="/agents">
        <span className="text-2xl font-bold tracking-tight">Agents</span>
      </Link>
      {showButton && <CreateAgentModal />}
    </div>
  );
};
