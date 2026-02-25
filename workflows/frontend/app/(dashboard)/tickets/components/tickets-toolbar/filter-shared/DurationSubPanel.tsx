import { useCallback } from 'react';

interface DurationSubPanelProps {
  options: { key: string; value: number; label: string }[];
  selectedMin: number;
  selectedMax: number;
  onChange: (min: number, max: number) => void;
}

export function DurationSubPanel({
  options,
  selectedMin,
  selectedMax,
  onChange,
}: DurationSubPanelProps) {
  const handleMinChange = useCallback(
    (e: React.ChangeEvent<HTMLSelectElement>) => onChange(Number(e.target.value), selectedMax),
    [onChange, selectedMax],
  );

  const handleMaxChange = useCallback(
    (e: React.ChangeEvent<HTMLSelectElement>) => onChange(selectedMin, Number(e.target.value)),
    [onChange, selectedMin],
  );

  return (
    <div className="flex flex-col gap-2 py-2">
      <div className="flex items-center h-5 px-3 py-1.5">
        <span
          className="text-[10px] font-normal leading-3 text-[#8d8d8d] uppercase font-mono tracking-wide"
          style={{ fontFeatureSettings: "'calt' 0, 'liga' 0" }}
        >
          Filter by Duration
        </span>
      </div>

      <div className="flex flex-col gap-3 px-3 pb-1">
        <div className="flex flex-col gap-1">
          <span className="text-[11px] font-medium text-[#8d8d8d]">Minimum</span>
          <select
            value={selectedMin}
            onChange={handleMinChange}
            className="h-7 rounded-lg border border-black/[0.09] bg-[#fcfcfc] px-2 text-[12px] font-medium text-[#202020] outline-none"
          >
            {options.map((opt) => (
              <option key={`min-${opt.key}`} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <span className="text-[11px] font-medium text-[#8d8d8d]">Maximum</span>
          <select
            value={selectedMax}
            onChange={handleMaxChange}
            className="h-7 rounded-lg border border-black/[0.09] bg-[#fcfcfc] px-2 text-[12px] font-medium text-[#202020] outline-none"
          >
            {options.map((opt) => (
              <option key={`max-${opt.key}`} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </div>
    </div>
  );
}
