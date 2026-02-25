import { useEffect, useState } from 'react';
import { cn } from '@/lib/utils';

interface ProgressBarProps {
  duration?: number; // in milliseconds
  startProgress?: number; // in milliseconds
  className?: string;
  color?: string;
}

export const ProgressBar = ({
  duration = 60000, // default 1 minute in ms
  startProgress = 0,
  className,
  color = 'bg-blue-500',
}: ProgressBarProps) => {
  // Initialize with the correct starting progress percentage
  const initialProgress = Math.min((startProgress / duration) * 100, 100);
  const [progress, setProgress] = useState(initialProgress);

  useEffect(() => {
    // Calculate the remaining time
    const remainingTime = duration - startProgress;

    // If we've already reached 100%, don't start the animation
    if (remainingTime <= 0) {
      setProgress(100);
      return;
    }

    const startTime = Date.now();

    const updateProgress = () => {
      const currentTime = Date.now();
      const elapsedSinceStart = currentTime - startTime;
      const totalElapsed = startProgress + elapsedSinceStart;
      const newProgress = Math.min((totalElapsed / duration) * 100, 100);

      // Only update if the progress has changed by at least 0.1%
      if (Math.abs(newProgress - progress) > 0.1) {
        setProgress(newProgress);
      }

      // Make sure we continue the animation
      if (newProgress < 100) {
        requestAnimationFrame(updateProgress);
      }
    };

    // Start the animation
    const animationId = requestAnimationFrame(updateProgress);

    // Clean up when unmounting or when dependencies change
    return () => {
      cancelAnimationFrame(animationId);
    };
  }, [duration, startProgress]);

  return (
    <div className={cn('w-full h-[2px] bg-black/10 overflow-hidden', className)}>
      <div
        className={cn(color, 'h-full')} // Removed transition to see if that's causing issues
        style={{ width: `${progress}%` }}
      />
    </div>
  );
};
