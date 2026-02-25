import { TicketMedium } from '@/app/(dashboard)/dashboard/types';

interface TimeUnit {
  divisor: number;
  unit: string;
}

export const getDivisorAndUnit = (medium: string | undefined): TimeUnit => {
  if (medium === TicketMedium.CHAT || medium === TicketMedium.VOICE)
    return { divisor: 1, unit: 'sec' };
  if (medium === 'email') return { divisor: 3600, unit: 'hr' };
  return { divisor: 60, unit: 'min' };
};

export const getUnitLabel = (medium: string | undefined): string => {
  if (medium === TicketMedium.CHAT || medium === TicketMedium.VOICE) return 'sec';
  if (medium === 'email') return 'hr';
  return 'min';
};
