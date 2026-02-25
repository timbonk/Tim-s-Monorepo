import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const FocusIcon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 1.5, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 20}
      height={props.height ?? 20}
      viewBox="0 0 12 12"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>focus</title>}
      <g
        fill="none"
        stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
      >
        <circle cx="6" cy="6" r="1.75"></circle>
        <path d="m1.25,4.25v-1c0-1.105.895-2,2-2h1"></path>
        <path d="m7.75,1.25h1c1.105,0,2,.895,2,2v1"></path>
        <path d="m10.75,7.75v1c0,1.105-.895,2-2,2h-1"></path>
        <path d="m4.25,10.75h-1c-1.105,0-2-.895-2-2v-1"></path>
      </g>
    </svg>
  );
};

export default FocusIcon;
