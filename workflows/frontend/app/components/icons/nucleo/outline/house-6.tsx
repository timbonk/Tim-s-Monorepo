import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const House6Icon = (props: IconProps) => {
  const { strokewidth = 1.5, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 20}
      height={props.height ?? 20}
      viewBox="0 0 12 12"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>house-6</title>}
      <g
        fill="none"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
        stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
      >
        <polyline points=".75 3.798 6 .75 11.25 3.798"></polyline>
        <line x1="6" y1="10.75" x2="6" y2="8"></line>
        <path d="m10.25,5.798v3.952c0,.552-.448,1-1,1H2.75c-.552,0-1-.448-1-1v-3.952"></path>
      </g>
    </svg>
  );
};

export default House6Icon;
