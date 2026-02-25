import { LoadingSpinner } from './loading-spinner';
import Lottie from 'lottie-react';
import { useEffect, useState } from 'react';

interface LottieViewProps {
  url: string;
}

export const LottieView = ({ url }: LottieViewProps) => {
  const [lottieData, setLottieData] = useState<any>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [totalFrames, setTotalFrames] = useState(0);

  useEffect(() => {
    const fetchLottieAnimation = async () => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await fetch(url);
        if (!response.ok) {
          throw new Error('Failed to fetch Lottie animation');
        }

        const data = await response.json();
        setLottieData(data);
        // 'op' is the total frames in Lottie JSON
        setTotalFrames(data.op * 0.7 || 0);
      } catch (error) {
        console.error('Error loading Lottie animation:', error);
        setError(error instanceof Error ? error.message : 'Failed to load animation');
      } finally {
        setIsLoading(false);
      }
    };

    fetchLottieAnimation();
  }, [url]);

  if (isLoading) {
    return <LoadingSpinner />;
  }

  if (error) {
    return (
      <div className="text-red-400 text-center px-4">
        <p>Failed to load animation</p>
        <p className="text-sm mt-1">{error}</p>
      </div>
    );
  }

  if (!lottieData) {
    return <div className="text-secondary">No animation data available</div>;
  }

  return (
    <Lottie
      animationData={lottieData}
      loop={false}
      autoplay={true}
      initialSegment={[0, Math.floor(totalFrames)]}
      className="w-64 h-64"
      onError={(error) => {
        console.error('Lottie playback error:', error);
        setError('Failed to play animation');
      }}
    />
  );
};
