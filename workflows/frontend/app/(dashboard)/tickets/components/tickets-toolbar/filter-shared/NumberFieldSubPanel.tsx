import { useCallback } from 'react';
import { FilterCheckbox } from './FilterCheckbox';
import { CustomFieldFilterMode, type NumberRange } from '../../../types';

function buildNumberRange(min: string, max: string): NumberRange | null {
  const gte = min !== '' ? parseFloat(min) : undefined;
  const lte = max !== '' ? parseFloat(max) : undefined;
  if (gte === undefined && lte === undefined) return null;
  const result: NumberRange = {};
  if (gte !== undefined && !isNaN(gte)) result.gte = gte;
  if (lte !== undefined && !isNaN(lte)) result.lte = lte;
  return Object.keys(result).length > 0 ? result : null;
}

interface NumberFieldSubPanelProps {
  label: string;
  hasPresence: boolean;
  minVal: string;
  maxVal: string;
  onChange: (values: (string | NumberRange)[]) => void;
}

export function NumberFieldSubPanel({
  label,
  hasPresence,
  minVal,
  maxVal,
  onChange,
}: NumberFieldSubPanelProps) {
  const handlePresenceToggle = useCallback(() => {
    if (hasPresence) {
      const range = buildNumberRange(minVal, maxVal);
      onChange(range ? [range] : []);
    } else {
      onChange([CustomFieldFilterMode.PRESENCE]);
    }
  }, [onChange, hasPresence, minVal, maxVal]);

  const handleMinChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const range = buildNumberRange(e.target.value, maxVal);
      onChange(range ? [range] : []);
    },
    [onChange, maxVal],
  );

  const handleMaxChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const range = buildNumberRange(minVal, e.target.value);
      onChange(range ? [range] : []);
    },
    [onChange, minVal],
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
          <>
            <div className="flex flex-col gap-1">
              <span className="text-[11px] font-medium text-[#8d8d8d]">Minimum</span>
              <input
                type="number"
                placeholder="Min"
                value={minVal}
                onChange={handleMinChange}
                className="h-7 rounded-lg border border-black/[0.09] bg-[#fcfcfc] px-2 text-[12px] font-medium text-[#202020] placeholder:text-[#8d8d8d] outline-none"
              />
            </div>
            <div className="flex flex-col gap-1">
              <span className="text-[11px] font-medium text-[#8d8d8d]">Maximum</span>
              <input
                type="number"
                placeholder="Max"
                value={maxVal}
                onChange={handleMaxChange}
                className="h-7 rounded-lg border border-black/[0.09] bg-[#fcfcfc] px-2 text-[12px] font-medium text-[#202020] placeholder:text-[#8d8d8d] outline-none"
              />
            </div>
          </>
        )}
      </div>
    </div>
  );
}
