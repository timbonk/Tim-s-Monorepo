'use client';

import { useEffect } from 'react';
import { useAtom, useSetAtom } from 'jotai';
import {
  audioInstanceAtom,
  isPlayingAtom,
  currentTimeAtom,
  durationAtom,
  audioPlayerInitializedAtom,
  muteAtom,
  isLoadingAtom,
  playbackRateAtom,
} from '../lib/audioAtoms';

// This keeps the global audio instance in sync with the current jotai state.
const AudioEngine = () => {
  const [audioInstance, setAudioInstance] = useAtom(audioInstanceAtom);
  const [isPlaying, setIsPlaying] = useAtom(isPlayingAtom);
  const [isMuted] = useAtom(muteAtom);
  const [playbackRate] = useAtom(playbackRateAtom);
  const setCurrentTime = useSetAtom(currentTimeAtom);
  const setDuration = useSetAtom(durationAtom);
  const setIsLoading = useSetAtom(isLoadingAtom);
  const [isInitialized, setIsInitialized] = useAtom(audioPlayerInitializedAtom);

  useEffect(() => {
    if (isPlaying && !isInitialized) setIsInitialized(true);
  }, [isPlaying, isInitialized, setIsInitialized]);

  // set the audio instance when the component mounts. We didn't initialize in audioAtoms since Audio only exists in the browser.
  useEffect(() => {
    setAudioInstance(new Audio());
    return () => setAudioInstance(null);
  }, [setAudioInstance]);

  useEffect((): void | (() => void) => {
    if (audioInstance) {
      const handleTimeUpdate = () => {
        setCurrentTime(audioInstance.currentTime);
      };

      const handleLoadedData = () => {
        setDuration(audioInstance.duration);
      };

      const handleEnded = () => {
        setIsPlaying(false);
      };

      const handleLoadStart = () => setIsLoading(true);
      const handleWaiting = () => setIsLoading(true);
      const handleCanPlay = () => setIsLoading(false);
      const handlePlaying = () => setIsLoading(false);

      audioInstance.addEventListener('timeupdate', handleTimeUpdate);
      audioInstance.addEventListener('loadeddata', handleLoadedData);
      audioInstance.addEventListener('ended', handleEnded);
      audioInstance.addEventListener('loadstart', handleLoadStart);
      audioInstance.addEventListener('waiting', handleWaiting);
      audioInstance.addEventListener('canplay', handleCanPlay);
      audioInstance.addEventListener('playing', handlePlaying);

      return () => {
        audioInstance.removeEventListener('timeupdate', handleTimeUpdate);
        audioInstance.removeEventListener('loadeddata', handleLoadedData);
        audioInstance.removeEventListener('ended', handleEnded);
        audioInstance.removeEventListener('loadstart', handleLoadStart);
        audioInstance.removeEventListener('waiting', handleWaiting);
        audioInstance.removeEventListener('canplay', handleCanPlay);
        audioInstance.removeEventListener('playing', handlePlaying);
      };
    }
  }, [audioInstance, setCurrentTime, setDuration, setIsPlaying, setIsLoading]);

  useEffect(() => {
    if (audioInstance) {
      if (isPlaying) {
        audioInstance.play().catch((e: any) => console.error('Error playing audio:', e));
      } else {
        audioInstance.pause();
      }
    }
  }, [isPlaying, audioInstance]);

  // Sync Mute
  useEffect(() => {
    if (audioInstance) {
      audioInstance.muted = isMuted;
    }
  }, [isMuted, audioInstance]);

  // Sync Playback Rate
  useEffect(() => {
    if (audioInstance) {
      audioInstance.playbackRate = playbackRate;
    }
  }, [playbackRate, audioInstance]);

  return null;
};

export default AudioEngine;
