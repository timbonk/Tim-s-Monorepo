import { cn } from '@/lib/utils';
import { TOOLBAR_ELEVATION_SHADOW } from '../constants';

export function FilterCheckbox({ checked }: { checked: boolean }) {
  return (
    <div className="flex items-center justify-center size-5 rounded-[6px]">
      <div
        className={cn(
          'flex items-center justify-center size-4 rounded overflow-hidden',
          checked ? 'bg-[#202020]' : 'bg-[#fcfcfc]',
        )}
        style={{ boxShadow: TOOLBAR_ELEVATION_SHADOW }}
      >
        {checked && (
          <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
            <path
              d="M2.5 6L5 8.5L9.5 4"
              stroke="white"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        )}
      </div>
    </div>
  );
}
