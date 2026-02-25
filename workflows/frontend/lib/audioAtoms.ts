import { atom } from 'jotai';
import { atomWithStorage } from 'jotai/utils';
import { isVoiceTicket, ChatTicket } from '@/app/(dashboard)/tickets/types';
import { useSetAtom } from 'jotai';
import { useEffect } from 'react';
import { VoiceTicket } from '@/app/(dashboard)/tickets/types';

export const audioInstanceAtom = atom<HTMLAudioElement | null>(null);

export const currentTrackIndexAtom = atom<number | null>(null);
export const currentTrackAtom = atom<string | null>(null);
export const currentTrackIdAtom = atom<string | null>(null);

export const isPlayingAtom = atom<boolean>(false);
export const isAutoplayAtom = atom<boolean>(false);
export const isLoadingAtom = atom(false);

export const currentTimeAtom = atom<number>(0);

export const durationAtom = atom<number>(0);

export const volumeAtom = atom<number>(1);
export const previousVolumeAtom = atom<number>(1); // To store volume before muting

export const setVolumeAtom = atom(null, (get, set, newVolume: number) => {
  const audio = get(audioInstanceAtom);
  if (audio) {
    audio.volume = newVolume;
  }
  set(volumeAtom, newVolume);
});

export const muteAtom = atom(
  (get) => get(volumeAtom) === 0,
  (get, set, _, isMuted?: boolean) => {
    const isCurrentlyMuted = get(volumeAtom) === 0;
    if (isMuted === undefined) {
      // Toggle mute
      if (isCurrentlyMuted) {
        const prevVolume = get(previousVolumeAtom);
        set(volumeAtom, prevVolume > 0 ? prevVolume : 1);
      } else {
        set(previousVolumeAtom, get(volumeAtom));
        set(volumeAtom, 0);
      }
    } else {
      // Set mute to a specific value
      if (isMuted && !isCurrentlyMuted) {
        set(previousVolumeAtom, get(volumeAtom));
        set(volumeAtom, 0);
      } else if (!isMuted && isCurrentlyMuted) {
        const prevVolume = get(previousVolumeAtom);
        set(volumeAtom, prevVolume > 0 ? prevVolume : 1);
      }
    }
  },
);

// Used to determine visibility in the Sidebar only once audio player has been played once
export const audioPlayerInitializedAtom = atom<boolean>(false);

export const playbackRateAtom = atomWithStorage<number>('audio-playback-rate', 1);

export const loadTrackAtom = atom(
  null,
  async (get, set, trackInfo: { url: string; id: string; index: number; isPlaying?: boolean }) => {
    const audio = get(audioInstanceAtom);
    const currentId = get(currentTrackIdAtom);

    if (audio && trackInfo.id !== currentId) {
      // Pause the current audio before loading new track
      audio.pause();

      audio.src = trackInfo.url;
      audio.load();

      // Apply current playback rate to the new track
      const currentPlaybackRate = get(playbackRateAtom);
      audio.playbackRate = currentPlaybackRate;

      set(currentTrackAtom, trackInfo.url);
      set(currentTrackIdAtom, trackInfo.id);
      set(currentTrackIndexAtom, trackInfo.index);
      set(currentTimeAtom, 0);
      set(durationAtom, 0);
      set(isPlayingAtom, trackInfo.isPlaying || false);
      if (trackInfo.isPlaying) {
        audio.play().catch(() => set(isPlayingAtom, false));
      }
    }
  },
);

export const togglePlayPauseAtom = atom(null, (get, set) => {
  const audio = get(audioInstanceAtom);
  const isPlaying = get(isPlayingAtom);
  if (audio) {
    isPlaying ? audio.pause() : audio.play();
    set(isPlayingAtom, !isPlaying);
  }
});

export const seekAtom = atom(null, (get, set, time: number) => {
  const audio = get(audioInstanceAtom);
  if (audio) {
    audio.currentTime = time;
    set(currentTimeAtom, time);
  }
});

export const voiceTicketsAtom = atom<VoiceTicket[]>([]);

export const useUpdateVoiceTicketsFromQuery = (
  tickets: { tickets: (VoiceTicket | ChatTicket)[] } | undefined,
) => {
  const setVoiceTickets = useSetAtom(voiceTicketsAtom);

  useEffect(() => {
    if (tickets?.tickets) {
      const voiceTickets = tickets.tickets.filter(isVoiceTicket);
      setVoiceTickets(voiceTickets);
    }
  }, [tickets, setVoiceTickets]);
};
