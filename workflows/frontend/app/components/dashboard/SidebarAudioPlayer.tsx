import React, { useContext } from 'react';
import {
  MoreOptions,
  MuteButton,
  PlayerTime,
  PlayPauseButton,
  SeekBar,
  PreviousButton,
  NextButton,
  VolumeSlider,
  PlayerControlsContext,
} from '@/components/media/audio/PlayerControls';

export const SidebarAudioPlayer = () => {
  const audioPlayer = useContext(PlayerControlsContext);
  return (
    <div className="w-full max-w-lg mx-auto text-primary bg-background-secondary rounded-md p-4 border border-border/60">
      <div className="space-y-1 mb-3">
        <SeekBar
          currentTime={audioPlayer.currentTime}
          duration={audioPlayer.duration}
          handleSeek={audioPlayer.handleSeek}
        />
        <div className="flex justify-between text-sm">
          <PlayerTime time={audioPlayer.currentTime} />
          <PlayerTime time={audioPlayer.duration} />
        </div>
      </div>

      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-2 w-[50%]">
          <MuteButton />
          <VolumeSlider />
        </div>
        <div className="flex items-center justify-center space-x-2 w-[40%]">
          <PreviousButton />
          <PlayPauseButton
            isLoading={audioPlayer.isLoading}
            isPlaying={audioPlayer.isPlaying}
            onClick={audioPlayer.togglePlayPause}
          />
          <NextButton />
        </div>
        <div className="flex items-center justify-end w-[10%]">
          <MoreOptions>
            <MoreOptions.Autoplay />
            <MoreOptions.PlaybackSpeed />
            <MoreOptions.CopyCallId />
            <MoreOptions.OpenTicketSheet />
          </MoreOptions>
        </div>
      </div>
    </div>
  );
};
