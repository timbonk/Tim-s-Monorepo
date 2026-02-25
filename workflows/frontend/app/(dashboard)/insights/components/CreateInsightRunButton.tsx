import { useState } from 'react';
import { TicketMedium } from '../types';
import { Button } from '@/components/ui/button';
import { Plus } from 'lucide-react';
import { CreateInsightRunModal } from './CreateInsightRunModal';

interface Props {
  onSuccess: () => void;
  ticketMedium: TicketMedium;
}

export const CreateInsightRunButton = ({ onSuccess, ticketMedium }: Props) => {
  const [isModalOpen, setIsModalOpen] = useState(false);

  return (
    <>
      <Button
        onClick={() => setIsModalOpen(true)}
        className="flex items-center gap-1 h-7"
        size="sm"
      >
        <Plus className="h-4 w-4" /> Generate insights
      </Button>
      <CreateInsightRunModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        onSuccess={onSuccess}
        ticketMedium={ticketMedium}
      />
    </>
  );
};
