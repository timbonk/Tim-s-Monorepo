import { BackgroundSound } from '@/app/(dashboard)/agents/types';

export const backgroundSoundList: Record<BackgroundSound, string> = {
  [BackgroundSound.NONE]: BackgroundSound.NONE,
  [BackgroundSound.CALL_CENTER]: BackgroundSound.CALL_CENTER,
  [BackgroundSound.COFFEE_SHOP]: BackgroundSound.COFFEE_SHOP,
};
