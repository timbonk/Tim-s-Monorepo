import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const TerminalIcon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 1.5, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 18}
      height={props.height ?? 18}
      viewBox="0 0 18 18"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>terminal</title>}
      <g
        fill="none"
        stroke={props.stroke ?? 'currentColor'}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
      >
        <polyline points="2.75 14.25 8 9 2.75 3.75" />
        <line
          x1="9.5"
          y1="14.25"
          x2="15.25"
          y2="14.25"
          stroke={props.secondaryfill ?? props.stroke ?? 'currentColor'}
        />
      </g>
    </svg>
  );
};

export default TerminalIcon;
