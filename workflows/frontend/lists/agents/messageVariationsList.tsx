import { SelectOption } from '@/components/inputs/StackedInputs';
import { MessageSquare, Shuffle } from 'lucide-react';

export const messageVariationsList: SelectOption[] = [
  {
    value: 'exact_welcome_msg',
    label: 'Exact message',
    icon: <MessageSquare className="h-3 w-3" />,
  },
  {
    value: 'smart_variation',
    label: 'Smart variation',
    icon: <Shuffle className="h-3 w-3" />,
  },
];
