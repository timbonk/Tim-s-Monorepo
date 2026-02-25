import { DamageRatingInfo } from './info-message-rating';
import { ImageInput, OpenAIMessage } from '@/app/(dashboard)/agents/types';
import { RootState } from '@/app/state';
import { Card } from '@/components/ui/card';
import { motion, AnimatePresence } from 'framer-motion';
import { Bot, ChevronDown, ChevronUp } from 'lucide-react';
import { useState } from 'react';
import { useSelector } from 'react-redux';

export const InfoMessage = ({ content }: InfoMessageProps) => {
  const [isOpen, setIsOpen] = useState(false);

  // Extract rating from the content that's being displayed
  const getRatingFromContent = (content: string): number => {
    const lines = content.split('\n');
    const ratingLine = lines.find((line) => line.includes('Rating decision: Rating'));
    if (ratingLine) {
      const match = ratingLine.match(/Rating (\d+)/);
      return match ? parseInt(match[1]) : 5;
    }
    return 5; // default rating
  };

  return (
    <div className="w-full">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center p-3 mb-2 w-full text-sm text-primary border border-border rounded hover:bg-hover transition-colors"
      >
        <div className="flex items-start gap-2 min-w-[120px]">
          <Bot className="w-4 h-4" />
          <span className="font-bold">Image agent:</span>
        </div>

        <div className="text-start w-full ml-2 flex justify-between items-center">
          <div>
            {(content as string).split('\n').map((line, i) => (
              <div key={i}>{line}</div>
            ))}
          </div>
          {isOpen ? (
            <ChevronUp className="w-4 h-4 ml-2 flex-shrink-0" />
          ) : (
            <ChevronDown className="w-4 h-4 ml-2 flex-shrink-0" />
          )}
        </div>
      </button>

      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="overflow-hidden"
          >
            <Card className="mt-2 bg-background-secondary text-primary shadow-sm border-border/60">
              <div className="p-4">
                <div className="text-xs uppercase font-semibold mb-3">
                  Refund Eligibility Details
                </div>
                <DamageRatingInfo rating={getRatingFromContent(content)} segment="A" />
              </div>
            </Card>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};

export const isImageArray = (content: OpenAIMessage['content']): content is ImageInput[] => {
  return (
    Array.isArray(content) &&
    content.every((item) => item.type === 'image_url' && 'image_url' in item)
  );
};

export const ImageGrid = ({ images }: { images: ImageInput[] }) => {
  return (
    <div
      className={`
        grid gap-2 ml-auto
        ${images.length === 1 ? 'grid-cols-1 w-fit' : ''}
        ${images.length === 2 ? 'grid-cols-2 w-fit' : ''}
        ${images.length > 2 ? 'grid-cols-3 w-fit' : ''}
      `}
    >
      {images.map((image: ImageInput, imgIndex: number) => (
        <div key={imgIndex} className="relative w-20 h-20">
          <img
            src={image.image_url.url}
            alt={`Image ${imgIndex + 1}`}
            className="rounded-lg object-cover w-full h-full"
            loading="lazy"
          />
        </div>
      ))}
    </div>
  );
};

interface InfoMessageProps {
  content: string;
}
interface OptionButtonSelectionProps {
  sendMessage: (messageContent: string | string[]) => void;
}
