import { useCallback } from 'react';
import { FilterCheckbox } from './FilterCheckbox';
import { CustomFieldFilterMode } from '../../../types';

interface StringFieldSubPanelProps {
  label: string;
  hasPresence: boolean;
  textValue: string;
  onChange: (values: string[]) => void;
}

export function StringFieldSubPanel({
  label,
  hasPresence,
  textValue,
  onChange,
}: StringFieldSubPanelProps) {
  const handlePresenceToggle = useCallback(() => {
    onChange(hasPresence ? (textValue ? [textValue] : []) : [CustomFieldFilterMode.PRESENCE]);
  }, [onChange, hasPresence, textValue]);

  const handleTextChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      onChange(e.target.value ? [e.target.value] : []);
    },
    [onChange],
  );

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

        {!hasPresence && (
          <div className="flex flex-col gap-1">
            <span className="text-[11px] font-medium text-[#8d8d8d]">Contains</span>
            <input
              type="text"
              placeholder="Type to filter..."
              value={textValue}
              onChange={handleTextChange}
              className="h-7 rounded-lg border border-black/[0.09] bg-[#fcfcfc] px-2 text-[12px] font-medium text-[#202020] placeholder:text-[#8d8d8d] outline-none"
            />
          </div>
        )}
      </div>
    </div>
  );
}
