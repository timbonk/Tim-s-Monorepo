import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const CircleDottedIcon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 1.5, ...restProps } = props;
  // All dots pick "fill" or default to #202020; does NOT use secondaryfill because these are filled dots
  const dotFill = props.fill ?? '#202020';
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 20}
      height={props.height ?? 20}
      viewBox="0 0 12 12"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>circle-dotted</title>}
      <g
        fill="none"
        stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
      >
        <circle cx="6" cy=".75" r=".75" strokeWidth={0} fill={dotFill}></circle>
        <circle cx="3.375" cy="1.453" r=".75" strokeWidth={0} fill={dotFill}></circle>
        <circle cx="1.453" cy="3.375" r=".75" strokeWidth={0} fill={dotFill}></circle>
        <circle cx=".75" cy="6" r=".75" strokeWidth={0} fill={dotFill}></circle>
        <circle cx="1.453" cy="8.625" r=".75" strokeWidth={0} fill={dotFill}></circle>
        <circle cx="3.375" cy="10.547" r=".75" strokeWidth={0} fill={dotFill}></circle>
        <circle cx="6" cy="11.25" r=".75" strokeWidth={0} fill={dotFill}></circle>
        <circle cx="8.625" cy="10.547" r=".75" strokeWidth={0} fill={dotFill}></circle>
        <circle cx="10.547" cy="8.625" r=".75" strokeWidth={0} fill={dotFill}></circle>
        <circle cx="11.25" cy="6" r=".75" strokeWidth={0} fill={dotFill}></circle>
        <circle cx="10.547" cy="3.375" r=".75" strokeWidth={0} fill={dotFill}></circle>
        <circle cx="8.625" cy="1.453" r=".75" strokeWidth={0} fill={dotFill}></circle>
      </g>
    </svg>
  );
};

export default CircleDottedIcon;
