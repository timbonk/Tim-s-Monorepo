import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const ArrowPerspDoorOutIcon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 1.5, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 20}
      height={props.height ?? 20}
      viewBox="0 0 18 18"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>arrow-persp-door-out</title>}
      <g
        fill="none"
        stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
      >
        <path d="M9.712,3.75l4.158-1.512c.652-.237,1.342,.246,1.342,.94V14.822c0,.694-.69,1.177-1.342,.94l-4.158-1.512"></path>
        <polyline points="6.212 5.5 2.712 9 6.212 12.5"></polyline>
        <line x1="2.712" y1="9" x2="10.212" y2="9"></line>
      </g>
    </svg>
  );
};

export default ArrowPerspDoorOutIcon;
