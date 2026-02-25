import React, { useState, useEffect } from 'react';
import { TOOLBAR_ELEVATION_SHADOW } from '../constants';

interface TimeInputFieldProps {
  hour: number;
  minute: number;
  amPm: 'AM' | 'PM';
  onHourChange: (h: number) => void;
  onMinuteChange: (m: number) => void;
  onAmPmChange: (ap: 'AM' | 'PM') => void;
}

export const TimeInputField: React.FC<TimeInputFieldProps> = ({
  hour,
  minute,
  amPm,
  onHourChange,
  onMinuteChange,
  onAmPmChange,
}) => {
  const [hourStr, setHourStr] = useState(hour.toString());
  const [minuteStr, setMinuteStr] = useState(minute.toString().padStart(2, '0'));

  useEffect(() => {
    setHourStr(hour.toString());
  }, [hour]);
  useEffect(() => {
    setMinuteStr(minute.toString().padStart(2, '0'));
  }, [minute]);

  const cycleHour = (dir: 1 | -1) => {
    const next = hour + dir;
    onHourChange(next > 12 ? 1 : next < 1 ? 12 : next);
  };

  const cycleMinute = (dir: 1 | -1) => {
    const next = minute + dir;
    onMinuteChange(next > 59 ? 0 : next < 0 ? 59 : next);
  };

  return (
    <div
      className="flex items-center h-8 px-2.5 rounded-lg bg-[#fcfcfc] flex-1 min-w-0"
      style={{ boxShadow: TOOLBAR_ELEVATION_SHADOW }}
    >
      <input
        type="text"
        inputMode="numeric"
        value={hourStr}
        onChange={(e) => {
          const raw = e.target.value.replace(/\D/g, '').slice(-2);
          setHourStr(raw);
          const val = parseInt(raw);
          if (!isNaN(val) && val >= 1 && val <= 12) onHourChange(val);
        }}
        onKeyDown={(e) => {
          if (e.key === 'ArrowUp') {
            e.preventDefault();
            cycleHour(1);
          }
          if (e.key === 'ArrowDown') {
            e.preventDefault();
            cycleHour(-1);
          }
        }}
        onFocus={(e) => e.target.select()}
        onBlur={() => {
          const val = parseInt(hourStr);
          if (isNaN(val) || val < 1 || val > 12) {
            onHourChange(12);
            setHourStr('12');
          } else {
            onHourChange(val);
            setHourStr(val.toString());
          }
        }}
        className="w-[18px] text-center text-[12px] font-mono font-medium text-[#202020] bg-transparent outline-none rounded py-0.5 hover:bg-black/[0.04] focus:bg-black/[0.06] transition-colors [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
      />
      <span className="text-[12px] font-mono font-medium text-[#646464] select-none mx-px">:</span>
      <input
        type="text"
        inputMode="numeric"
        value={minuteStr}
        onChange={(e) => {
          const raw = e.target.value.replace(/\D/g, '').slice(-2);
          setMinuteStr(raw);
          const val = parseInt(raw);
          if (!isNaN(val) && val >= 0 && val <= 59) onMinuteChange(val);
        }}
        onKeyDown={(e) => {
          if (e.key === 'ArrowUp') {
            e.preventDefault();
            cycleMinute(1);
          }
          if (e.key === 'ArrowDown') {
            e.preventDefault();
            cycleMinute(-1);
          }
        }}
        onFocus={(e) => e.target.select()}
        onBlur={() => {
          const val = parseInt(minuteStr);
          if (isNaN(val) || val < 0 || val > 59) {
            onMinuteChange(0);
            setMinuteStr('00');
          } else {
            onMinuteChange(val);
            setMinuteStr(val.toString().padStart(2, '0'));
          }
        }}
        className="w-[22px] text-center text-[12px] font-mono font-medium text-[#202020] bg-transparent outline-none rounded py-0.5 hover:bg-black/[0.04] focus:bg-black/[0.06] transition-colors [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
      />
      <button
        type="button"
        onClick={() => {
          onAmPmChange(amPm === 'AM' ? 'PM' : 'AM');
        }}
        className="text-[11px] font-mono font-medium text-[#646464] ml-1.5 px-1.5 py-0.5 rounded-md bg-black/[0.05] hover:bg-black/[0.1] active:bg-black/[0.14] transition-colors select-none"
      >
        {amPm}
      </button>
      <svg
        width="14"
        height="14"
        viewBox="0 0 14 14"
        fill="none"
        className="shrink-0 text-[#cecece] ml-auto"
      >
        <circle cx="7" cy="7" r="5" stroke="currentColor" strokeWidth="1.25" />
        <path
          d="M7 4.5V7L8.5 8.5"
          stroke="currentColor"
          strokeWidth="1.25"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    </div>
  );
};
