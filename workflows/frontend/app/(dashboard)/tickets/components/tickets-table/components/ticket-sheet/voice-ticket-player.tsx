import {
  MoreOptions,
  MuteButton,
  PlayerControlsContext,
  PlayerTime,
  PlayPauseButton,
  SeekBar,
} from '@/components/media/audio/PlayerControls';
import React, { useContext } from 'react';

interface VoiceTicketPlayerProps {
  callId?: string;
  isLoading: boolean;
  duration: number;
  setTrack: () => void;
}

export const VoiceTicketPlayer: React.FC<VoiceTicketPlayerProps> = (props) => {
  const audioPlayer = useContext(PlayerControlsContext);

  const isActiveTicket = audioPlayer.trackId === props.callId;

  return (
    <div className="mt-2 w-[320px] bg-background-secondary rounded-full overflow-hidden">
      <div className="h-[32px] p-2 space-x-2 overflow-hidden flex items-center">
        <PlayPauseButton
          isLoading={isActiveTicket ? audioPlayer.isLoading : props.isLoading}
          isPlaying={isActiveTicket ? audioPlayer.isPlaying : false}
          onClick={isActiveTicket ? audioPlayer.togglePlayPause : props.setTrack}
        />
        <div className="text-primary text-sm whitespace-nowrap font-sans space-x-1">
          <PlayerTime time={isActiveTicket ? audioPlayer.currentTime : 0} />
          <span>/</span>
          <PlayerTime time={isActiveTicket ? audioPlayer.duration : props.duration} />
        </div>
        <SeekBar
          currentTime={isActiveTicket ? audioPlayer.currentTime : 0}
          duration={isActiveTicket ? audioPlayer.duration : props.duration}
          handleSeek={isActiveTicket ? audioPlayer.handleSeek : () => {}}
          disabled={!isActiveTicket}
        />
        <MuteButton />
        <MoreOptions>
          <MoreOptions.Autoplay />
          <MoreOptions.PlaybackSpeed />
          <MoreOptions.CopyCallId />
        </MoreOptions>
      </div>
    </div>
  );
};
