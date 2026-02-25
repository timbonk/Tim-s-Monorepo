import { AlignLeft, AlignCenter, AlignJustify } from 'lucide-react';

export const messageLengthOptionsList = {
  short: {
    icon: <AlignLeft className="h-4 w-4" />,
    label: 'Short',
    description: 'Brief and concise responses',
  },
  medium: {
    icon: <AlignCenter className="h-4 w-4" />,
    label: 'Medium',
    description: 'Balanced length responses',
  },
  long: {
    icon: <AlignJustify className="h-4 w-4" />,
    label: 'Long',
    description: 'Detailed explanations',
  },
};
