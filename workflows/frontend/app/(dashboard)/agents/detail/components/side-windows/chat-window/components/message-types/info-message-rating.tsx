import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { cn } from '@/lib/utils';

interface DamageRatingInfoProps {
  rating?: number;
  segment?: string;
}

// Helper component for displaying the damage rating info
export const DamageRatingInfo = ({ rating = 3, segment = 'A+' }: DamageRatingInfoProps) => {
  const segments = ['A+', 'A', 'B', 'C', 'D'] as const;
  const damageLevels = [1, 2, 3, 4, 5] as const;

  type DamageLevel = (typeof damageLevels)[number];
  type Segment = (typeof segments)[number];

  const refundMatrix: Record<DamageLevel, Record<Segment, string>> = {
    1: {
      'A+': 'No Refund',
      A: 'No Refund',
      B: 'No Refund',
      C: 'No Refund',
      D: 'No Refund',
    },
    2: {
      'A+': 'No Refund',
      A: 'No Refund',
      B: 'No Refund',
      C: 'No Refund',
      D: 'No Refund',
    },
    3: {
      'A+': 'Refund',
      A: 'Refund',
      B: 'Refund',
      C: 'No Refund',
      D: 'No Refund',
    },
    4: {
      'A+': 'Refund',
      A: 'Refund',
      B: 'Refund',
      C: 'Refund',
      D: 'No Refund',
    },
    5: { 'A+': 'Refund', A: 'Refund', B: 'Refund', C: 'Refund', D: 'Refund' },
  };

  const ratingDescriptions: Record<DamageLevel, string> = {
    1: 'Great Condition / Unable to Identify Item.',
    2: 'Minor Imperfections. Safe to Consume.',
    3: 'Slightly Damaged, Not Clearly Spoiled, Questionable for Consumption.',
    4: 'Moderately Damaged, Clear Signs of Spoilage.',
    5: 'Clearly Damaged or Spoiled. Unsafe to Consume.',
  };

  return (
    <div className="space-y-4 text-sm text-primary bg-background-color">
      <div>
        <h3 className="font-medium mb-2">Current Rating: {rating}</h3>
        <p className="text-secondary mb-4">{ratingDescriptions[rating as DamageLevel]}</p>
      </div>

      <Table className="bg-background-color border-none">
        <TableHeader className="bg-background-color">
          <TableRow>
            <TableHead className="w-[100px]">
              CS Segment
              <br />
              Damage level
            </TableHead>
            {segments.map((seg) => (
              <TableHead key={seg} className="text-center">
                {seg}
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {damageLevels.map((level) => (
            <TableRow key={level}>
              <TableCell className="font-medium">{level}</TableCell>
              {segments.map((seg) => (
                <TableCell
                  key={`${level}-${seg}`}
                  className={cn(
                    'text-center',
                    level === rating &&
                      seg === segment &&
                      refundMatrix[level][seg] === 'Refund' &&
                      'border-2 border-border shadow-md rounded-lg text-green-600',
                    level === rating &&
                      seg === segment &&
                      refundMatrix[level][seg] === 'No Refund' &&
                      'border-2 border-border shadow-md rounded-lg text-red-600',
                  )}
                >
                  {refundMatrix[level][seg]}
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
};
