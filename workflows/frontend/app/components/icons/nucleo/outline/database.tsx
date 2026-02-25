import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const DatabaseIcon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 2.25, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 18}
      height={props.height ?? 18}
      viewBox="0 0 18 18"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>database</title>}
      <g
        fill="none"
        stroke={props.stroke ?? 'currentColor'}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
      >
        <ellipse cx="9" cy="4.25" rx="6.25" ry="2.25" />
        <path d="M2.75,4.25V13.75c0,1.243,2.798,2.25,6.25,2.25s6.25-1.007,6.25-2.25V4.25" />
        <path d="M2.75,9c0,1.243,2.798,2.25,6.25,2.25s6.25-1.007,6.25-2.25" />
      </g>
    </svg>
  );
};

export default DatabaseIcon;
