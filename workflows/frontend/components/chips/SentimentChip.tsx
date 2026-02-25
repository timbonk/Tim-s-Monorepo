import { Sentiment } from '@/app/(dashboard)/tickets/types';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { cn } from '@/lib/utils';
import { FaceFrownIcon, FaceSmileIcon } from '@heroicons/react/20/solid';
import { SmilePlusIcon } from 'lucide-react';

interface SentimentChipProps {
  sentiment: string;
  className?: string;
  reasoning?: string[];
  hideBackground?: boolean;
  isSecondary?: boolean;
}

export const SentimentChip = ({
  sentiment,
  className,
  reasoning,
  hideBackground,
  isSecondary,
}: SentimentChipProps) => {
  let classColor = '';
  let icon = null;

  // Determine styling based on sentiment
  if (sentiment === Sentiment.VERY_HAPPY) {
    classColor = `${hideBackground ? '' : 'bg-sentiment-very-happy/10'} ${isSecondary ? 'text-secondary' : 'text-sentiment-very-happy'} ring-sentiment-very-happy/40`;
    icon = <SmilePlusIcon className="h-3.5 w-3.5 mr-1" />;
  } else if (sentiment === Sentiment.HAPPY) {
    classColor = `${hideBackground ? '' : 'bg-sentiment-happy/10'} ${isSecondary ? 'text-secondary' : 'text-sentiment-happy'} ring-sentiment-happy/40`;
    icon = <FaceSmileIcon className="h-3.5 w-3.5 mr-1" />;
  } else if (sentiment === Sentiment.NEUTRAL) {
    classColor = `${hideBackground ? '' : 'bg-sentiment-neutral/10'} ${isSecondary ? 'text-secondary' : 'text-sentiment-neutral'} ring-sentiment-neutral/40`;
  } else if (sentiment === Sentiment.UNHAPPY) {
    classColor = `${hideBackground ? '' : 'bg-sentiment-unhappy/10'} ${isSecondary ? 'text-secondary' : 'text-sentiment-unhappy'} ring-sentiment-unhappy/40`;
    icon = <FaceFrownIcon className="h-3.5 w-3.5 mr-1" />;
  } else {
    classColor = `${hideBackground ? '' : 'bg-gray-500/10'} ${isSecondary ? 'text-secondary' : 'text-gray-300'} ring-gray-200/40`;
    icon = <FaceSmileIcon className="h-3.5 w-3.5 mr-1" />;
  }

  return (
    <div className="relative group/sentiment-chip">
      <div
        className={cn(
          'inline-flex items-center rounded-md px-2 py-1 text-xs cursor-default',
          classColor,
          className,
        )}
      >
        {icon}
        {stringToSentenceCase(sentiment)}
      </div>

      {reasoning && reasoning?.length > 0 && (
        <div className="absolute z-10 invisible group-hover/sentiment-chip:visible opacity-0 group-hover/sentiment-chip:opacity-100 transition-opacity duration-200 top-full right-0 mt-2 w-max max-w-sm">
          <div className="absolute h-2 w-full top-[-8px]"></div>
          <div className="bg-background-secondary border border-border/60 text-primary text-xs rounded-md py-1.5 px-3 shadow-md relative">
            {reasoning.map((reason, index) => (
              <div key={index} className={index > 0 ? 'mt-2' : ''}>
                {reason}
              </div>
            ))}
            <div className="absolute w-2 h-2 bg-background-secondary border-t border-l border-border/60 transform rotate-45 right-4 -translate-x-1/2 top-[-5px]"></div>
          </div>
        </div>
      )}
    </div>
  );
};
