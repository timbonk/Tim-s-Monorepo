import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { useQueryClient } from '@tanstack/react-query';
import React, { createContext, useCallback, useContext } from 'react';
import { useAtom, useSetAtom, useAtomValue } from 'jotai';
import {
  Play,
  Pause,
  Volume2,
  VolumeOff,
  LoaderCircle,
  MoreVertical,
  Check,
  SkipBack,
  SkipForward,
} from 'lucide-react';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuPortal,
  DropdownMenuSub,
  DropdownMenuSubContent,
  DropdownMenuSubTrigger,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import {
  isPlayingAtom,
  isLoadingAtom,
  currentTimeAtom,
  durationAtom,
  togglePlayPauseAtom,
  seekAtom,
  muteAtom,
  playbackRateAtom,
  audioInstanceAtom,
  currentTrackIdAtom,
  currentTrackIndexAtom,
  loadTrackAtom,
  volumeAtom,
  setVolumeAtom,
  isAutoplayAtom,
  voiceTicketsAtom,
} from '../../../lib/audioAtoms';
import {
  useLazyVoiceRecordingPresignedURL,
  useTickets,
} from '@/app/(dashboard)/tickets/page.state';
import { cn } from '@/lib/utils';
import { ChatTicket, isVoiceTicket, VoiceTicket } from '@/app/(dashboard)/tickets/types';
import { toast } from 'sonner';
import { APP_ROUTES } from '@/app/routes';

const formatTime = (timeInSeconds: number): string => {
  if (isNaN(timeInSeconds) || timeInSeconds < 0) {
    return '0:00';
  }
  const minutes = Math.floor(timeInSeconds / 60);
  const seconds = Math.floor(timeInSeconds % 60);
  return `${String(minutes)}:${String(seconds).padStart(2, '0')}`;
};

// 1. Create Context
interface PlayerControlsContextProps {
  isPlaying: boolean;
  isLoading: boolean;
  currentTime: number;
  duration: number;
  isMuted: boolean;
  setIsMuted: (isMuted: boolean) => void;
  volume: number;
  setVolume: (volume: number) => void;
  isAutoplay: boolean;
  setIsAutoplay: (autoplay: boolean) => void;
  audioInstance: HTMLAudioElement | null;
  trackId: string | null;
  togglePlayPause: () => void;
  handleSeek: (event: React.ChangeEvent<HTMLInputElement>) => void;
  playbackRate: number;
  setPlaybackRate: (rate: number) => void;
  handleNext: () => Promise<void>;
  handlePrevious: () => Promise<void>;
  hasNextVoiceTicket: boolean;
  hasPreviousVoiceTicket: boolean;
  progressPercent: number;
}

const DEFAULT_PLAYER_CONTROLS_CONTEXT: PlayerControlsContextProps = {
  isPlaying: false,
  isLoading: false,
  currentTime: 0,
  duration: 0,
  isMuted: false,
  setIsMuted: () => {},
  volume: 1,
  setVolume: () => {},
  isAutoplay: false,
  setIsAutoplay: () => {},
  audioInstance: null,
  trackId: null,
  togglePlayPause: () => {},
  handleSeek: () => {},
  playbackRate: 1,
  setPlaybackRate: () => {},
  handleNext: async () => {},
  handlePrevious: async () => {},
  hasNextVoiceTicket: false,
  hasPreviousVoiceTicket: false,
  progressPercent: 0,
};

export const PlayerControlsContext = createContext<PlayerControlsContextProps>(
  DEFAULT_PLAYER_CONTROLS_CONTEXT,
);

// 2. Create Provider Component
export const PlayerControlsProvider = ({ children }: { children: React.ReactNode }) => {
  const tickets = useAtomValue(voiceTicketsAtom);
  const [isPlaying] = useAtom(isPlayingAtom);
  const [isLoading] = useAtom(isLoadingAtom);
  const [currentTime] = useAtom(currentTimeAtom);
  const [duration] = useAtom(durationAtom);
  const [isMuted, setIsMuted] = useAtom(muteAtom);
  const volume = useAtomValue(volumeAtom);
  const setVolume = useSetAtom(setVolumeAtom);
  const [isAutoplay, setIsAutoplay] = useAtom(isAutoplayAtom);
  const [audioInstance] = useAtom(audioInstanceAtom);
  const [trackId] = useAtom(currentTrackIdAtom);
  const [currentTrackIndex] = useAtom(currentTrackIndexAtom);
  const setTrack = useSetAtom(loadTrackAtom);

  const [, togglePlayPause] = useAtom(togglePlayPauseAtom);
  const [, seek] = useAtom(seekAtom);
  const [playbackRate, setPlaybackRate] = useAtom(playbackRateAtom);

  const handleSeek = (event: React.ChangeEvent<HTMLInputElement>) => {
    seek(Number(event.target.value));
  };

  const { mutateAsync: fetchPresignedURL } = useLazyVoiceRecordingPresignedURL();

  const findNextVoiceTicket = useCallback(
    (startIndex: number) => {
      if (!tickets || tickets.length === 0) return -1;
      for (let i = startIndex; i < tickets.length; i++) {
        if (isVoiceTicket(tickets[i])) return i;
      }
      return -1;
    },
    [tickets],
  );

  const findPreviousVoiceTicket = useCallback(
    (startIndex: number) => {
      if (!tickets || tickets.length === 0) return -1;
      for (let i = startIndex; i >= 0; i--) {
        if (isVoiceTicket(tickets[i])) return i;
      }
      return -1;
    },
    [tickets],
  );

  const handleNext = useCallback(async () => {
    if (currentTrackIndex !== null) {
      const nextIndex = findNextVoiceTicket(currentTrackIndex + 1);
      if (nextIndex !== -1 && isVoiceTicket(tickets?.[nextIndex])) {
        const { presigned_url } = await fetchPresignedURL(tickets[nextIndex].recording_url);
        setTrack({
          url: presigned_url,
          id: tickets[nextIndex].call_id,
          index: nextIndex,
          isPlaying: true,
        });
      }
    }
  }, [currentTrackIndex, findNextVoiceTicket, setTrack, tickets, fetchPresignedURL]);

  const handlePrevious = useCallback(async () => {
    if (currentTrackIndex !== null) {
      const previousIndex = findPreviousVoiceTicket(currentTrackIndex - 1);
      if (previousIndex !== -1 && isVoiceTicket(tickets?.[previousIndex])) {
        const { presigned_url } = await fetchPresignedURL(tickets[previousIndex].recording_url);
        setTrack({
          url: presigned_url,
          id: tickets[previousIndex].call_id,
          index: previousIndex,
          isPlaying: true,
        });
      }
    }
  }, [currentTrackIndex, findPreviousVoiceTicket, setTrack, tickets, fetchPresignedURL]);

  const hasNextVoiceTicket =
    currentTrackIndex !== null && findNextVoiceTicket(currentTrackIndex + 1) !== -1;
  const hasPreviousVoiceTicket =
    currentTrackIndex !== null && findPreviousVoiceTicket(currentTrackIndex - 1) !== -1;

  React.useEffect(() => {
    const onEnded = () => {
      if (isAutoplay) {
        handleNext();
      }
    };

    audioInstance?.addEventListener('ended', onEnded);

    return () => {
      audioInstance?.removeEventListener('ended', onEnded);
    };
  }, [audioInstance, isAutoplay, handleNext]);

  const progressPercent = duration > 0 ? (currentTime / duration) * 100 : 0;

  const value = {
    isPlaying,
    isLoading,
    currentTime,
    duration,
    isMuted,
    setIsMuted,
    volume,
    setVolume,
    isAutoplay,
    setIsAutoplay,
    audioInstance,
    trackId,
    togglePlayPause,
    handleSeek,
    playbackRate,
    setPlaybackRate,
    handleNext,
    handlePrevious,
    hasNextVoiceTicket,
    hasPreviousVoiceTicket,
    progressPercent,
  };

  return <PlayerControlsContext.Provider value={value}>{children}</PlayerControlsContext.Provider>;
};

// 3. Create Child Components
export const PreviousButton = () => {
  const { handlePrevious, hasPreviousVoiceTicket } = useContext(PlayerControlsContext);
  return (
    <button
      onClick={handlePrevious}
      disabled={!hasPreviousVoiceTicket}
      className="text-secondary focus:outline-none disabled:opacity-50"
      aria-label="Previous"
    >
      <SkipBack strokeWidth={1} className="w-4 h-4" />
    </button>
  );
};

interface PlayPauseButtonProps {
  isPlaying: boolean;
  isLoading: boolean;
  onClick: () => void;
}

export const PlayPauseButton = ({ isLoading, isPlaying, onClick }: PlayPauseButtonProps) => {
  return (
    <button
      onClick={onClick}
      className="text-secondary focus:outline-none"
      aria-label={isPlaying ? 'Pause' : 'Play'}
    >
      {isLoading ? (
        <LoaderCircle strokeWidth={1} className="w-4 h-4 animate-spin" />
      ) : isPlaying ? (
        <Pause strokeWidth={1} className="w-4 h-4" />
      ) : (
        <Play strokeWidth={1} className="w-4 h-4" />
      )}
    </button>
  );
};

export const NextButton = () => {
  const { handleNext, hasNextVoiceTicket } = useContext(PlayerControlsContext);
  return (
    <button
      onClick={handleNext}
      disabled={!hasNextVoiceTicket}
      className="text-secondary focus:outline-none disabled:opacity-50"
      aria-label="Next"
    >
      <SkipForward strokeWidth={1} className="w-4 h-4" />
    </button>
  );
};

interface PlayerTimeProps {
  time: number;
}
export const PlayerTime = ({ time }: PlayerTimeProps) => {
  return <span>{formatTime(time)}</span>;
};

type SeekBarProps = {
  currentTime: number;
  duration: number;
  disabled?: boolean;
  handleSeek: (event: React.ChangeEvent<HTMLInputElement>) => void;
};

export const SeekBar = ({ currentTime, duration, handleSeek, disabled }: SeekBarProps) => {
  const progressPercent = duration > 0 ? (currentTime / duration) * 100 : 0;
  return (
    <div className="relative w-full flex items-center" aria-label="Seek Bar">
      <input
        disabled={disabled}
        type="range"
        min="0"
        max={duration || 100}
        step="0.1"
        value={currentTime}
        onChange={handleSeek}
        className="w-full h-1.5 bg-gray-600 rounded-full appearance-none cursor-pointer"
        style={{
          background: `linear-gradient(to right, #6b7280 ${progressPercent}%, #a0a0a0 ${progressPercent}%)`,
        }}
      />
    </div>
  );
};

export const MuteButton = () => {
  const { isMuted, setIsMuted } = useContext(PlayerControlsContext);
  return (
    <button
      className={cn('text-secondary focus:outline-none')}
      aria-label="Mute Volume"
      onClick={() => setIsMuted(!isMuted)}
    >
      {isMuted ? (
        <VolumeOff strokeWidth={1} className="w-4 h-4" />
      ) : (
        <Volume2 strokeWidth={1} className="w-4 h-4" />
      )}
    </button>
  );
};

export const VolumeSlider = () => {
  const { volume, setVolume } = useContext(PlayerControlsContext);

  return (
    <div className="w-20 flex items-center">
      <input
        type="range"
        min="0"
        max="1"
        step="0.01"
        value={volume}
        onChange={(e) => setVolume(Number(e.target.value))}
        className="w-full h-1.5 bg-gray-600 rounded-full appearance-none cursor-pointer"
        style={{
          background: `linear-gradient(to right, #6b7280 ${volume * 100}%, #a0a0a0 ${
            volume * 100
          }%)`,
        }}
      />
    </div>
  );
};

const AutoplayOption = () => {
  const { isAutoplay, setIsAutoplay } = useContext(PlayerControlsContext);
  return (
    <DropdownMenuItem onClick={() => setIsAutoplay(!isAutoplay)}>
      Autoplay
      {isAutoplay && <Check className="w-4 h-4 ml-2" />}
    </DropdownMenuItem>
  );
};

const PlaybackSpeedOption = () => {
  const { playbackRate, setPlaybackRate } = useContext(PlayerControlsContext);
  return (
    <DropdownMenuSub>
      <DropdownMenuSubTrigger>Playback Speed</DropdownMenuSubTrigger>
      <DropdownMenuPortal>
        <DropdownMenuSubContent>
          {[0.5, 1, 1.5, 2].map((rate) => (
            <DropdownMenuItem key={rate} onClick={() => setPlaybackRate(rate)}>
              {rate}x{playbackRate === rate && <Check className="w-4 h-4 ml-2" />}
            </DropdownMenuItem>
          ))}
        </DropdownMenuSubContent>
      </DropdownMenuPortal>
    </DropdownMenuSub>
  );
};

/**
 * @deprecated This feature is not yet supported.
 * ENG-2711 Enabling this will require CORS for the call-recordings-gigaml bucket in AWS S3.
 */
const DownloadOption = () => {
  const { audioInstance, trackId } = useContext(PlayerControlsContext);
  return (
    <DropdownMenuItem
      disabled={!audioInstance?.src}
      onClick={async () => {
        if (audioInstance?.src) {
          try {
            const response = await fetch(audioInstance.src);
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const link = document.createElement('a');
            link.href = url;
            link.download = `${trackId || 'download'}.mp3`;
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
            window.URL.revokeObjectURL(url);
          } catch (error) {
            console.error('Download failed:', error);
          }
        }
      }}
    >
      Download
    </DropdownMenuItem>
  );
};

const CopyCallIdOption = () => {
  const { trackId } = useContext(PlayerControlsContext);
  if (!trackId) return null;
  return (
    <DropdownMenuItem
      onClick={() => {
        if (trackId) {
          navigator.clipboard.writeText(trackId);
          toast.success('Call ID copied to clipboard');
        }
      }}
    >
      Copy Call ID
    </DropdownMenuItem>
  );
};

const OpenTicketSheetOption = () => {
  const router = useRouter();
  const pathName = usePathname();
  const searchParams = useSearchParams();
  const queryClient = useQueryClient();
  const { trackId } = useContext(PlayerControlsContext);
  if (!trackId) return null;
  return (
    <DropdownMenuItem
      onClick={() => {
        if (trackId) {
          const isOnTicketsPage = pathName.includes(APP_ROUTES.TICKETS.ROOT);
          const params = isOnTicketsPage
            ? new URLSearchParams(searchParams)
            : new URLSearchParams();
          params.set('call_id', trackId);
          router.push(APP_ROUTES.TICKETS.ROOT + `?${params.toString()}`);
          // Ensure that even if we're on the same page, we invalidate the tickets query and open the sheet
          queryClient.invalidateQueries({ queryKey: ['tickets.table'] });
        }
      }}
    >
      Open Ticket Sheet
    </DropdownMenuItem>
  );
};

type MoreOptionsComponent = React.FC<{ children?: React.ReactNode }> & {
  Autoplay: typeof AutoplayOption;
  PlaybackSpeed: typeof PlaybackSpeedOption;
  Download: typeof DownloadOption;
  CopyCallId: typeof CopyCallIdOption;
  OpenTicketSheet: typeof OpenTicketSheetOption;
};

export const MoreOptions: MoreOptionsComponent = ({ children }) => {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button className="text-secondary focus:outline-none">
          <MoreVertical strokeWidth={1} className="w-4 h-4" />
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent>{children}</DropdownMenuContent>
    </DropdownMenu>
  );
};

MoreOptions.Autoplay = AutoplayOption;
MoreOptions.PlaybackSpeed = PlaybackSpeedOption;
MoreOptions.Download = DownloadOption;
MoreOptions.CopyCallId = CopyCallIdOption;
MoreOptions.OpenTicketSheet = OpenTicketSheetOption;
