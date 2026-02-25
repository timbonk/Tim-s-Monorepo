import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const DotsIcon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 1.2, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 20}
      height={props.height ?? 20}
      viewBox="0 0 12 12"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>dots</title>}
      <g
        fill="none"
        stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
      >
        <circle cx="6" cy="6" r="1" fill={props.fill ?? '#202020'} strokeWidth={0}></circle>
        <circle cx="2" cy="6" r="1" fill={props.fill ?? '#202020'} strokeWidth={0}></circle>
        <circle cx="10" cy="6" r="1" fill={props.fill ?? '#202020'} strokeWidth={0}></circle>
      </g>
    </svg>
  );
};

export default DotsIcon;
