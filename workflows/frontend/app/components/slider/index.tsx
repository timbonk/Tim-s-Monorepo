import cn from '@/utils/classnames';
import ReactSlider from 'react-slider';
import './style.css';
import { FC } from 'react';

type ISliderProps = {
  className?: string;
  thumbClassName?: string;
  trackClassName?: string;
  value: number;
  max?: number;
  min?: number;
  step?: number;
  disabled?: boolean;
  onChange: (value: number) => void;
};

// Create a type assertion to silence the TypeScript error
const ReactSliderComponent = ReactSlider as unknown as FC<any>;

const Slider: React.FC<ISliderProps> = ({
  className,
  thumbClassName,
  trackClassName,
  max,
  min,
  step,
  value,
  disabled,
  onChange,
}) => {
  return (
    <ReactSliderComponent
      disabled={disabled}
      value={isNaN(value) ? 0 : value}
      min={min || 0}
      max={max || 100}
      step={step || 1}
      className={cn('relative slider', className)}
      thumbClassName={cn(
        'absolute top-[-9px] w-2 h-5 border-[0.5px] border-components-silder-knob-border rounded-[3px] bg-components-silder-knob shadow-sm  focus:outline-none',
        !disabled && 'cursor-pointer',
        thumbClassName,
      )}
      trackClassName={cn('h-0.5 rounded-full slider-track', trackClassName)}
      onChange={onChange}
    />
  );
};

export default Slider;
