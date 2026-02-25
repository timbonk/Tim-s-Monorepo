import { useCallback } from 'react';
import { FilterCheckbox } from './FilterCheckbox';
import { CustomFieldFilterMode } from '../../../types';

interface ObjectFieldSubPanelProps {
  label: string;
  hasPresence: boolean;
  onChange: (values: string[]) => void;
}

export function ObjectFieldSubPanel({ label, hasPresence, onChange }: ObjectFieldSubPanelProps) {
  const handlePresenceToggle = useCallback(() => {
    onChange(hasPresence ? [] : [CustomFieldFilterMode.PRESENCE]);
  }, [onChange, hasPresence]);

  return (
    <div className="flex flex-col gap-2 py-2">
      <div className="flex items-center h-5 px-3 py-1.5">
        <span
          className="text-[10px] font-normal leading-3 text-[#8d8d8d] uppercase font-mono tracking-wide"
          style={{ fontFeatureSettings: "'calt' 0, 'liga' 0" }}
        >
          Filter by {label}
        </span>
      </div>

      <div className="flex flex-col gap-3 px-3 pb-1">
        <button
          type="button"
          onClick={handlePresenceToggle}
          className="flex items-center gap-2 h-7 px-1 py-1.5 rounded-lg hover:bg-black/[0.04] w-full"
        >
          <FilterCheckbox checked={hasPresence} />
          <span className="text-[12px] font-medium leading-4 text-[#202020]">
            Show tickets with this field
          </span>
        </button>
        <span className="text-[11px] text-[#8d8d8d] px-1">
          JSON fields only support presence filtering
        </span>
      </div>
    </div>
  );
}
