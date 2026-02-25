import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const ClipboardCheckIcon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 1.5, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 18}
      height={props.height ?? 18}
      viewBox="0 0 18 18"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>clipboard-check</title>}
      <g
        fill="none"
        stroke={props.stroke ?? 'currentColor'}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
      >
        <path d="M6.25,2.75h-1c-1.105,0-2,.895-2,2V14.25c0,1.105,.895,2,2,2h7.5c1.105,0,2-.895,2-2V4.75c0-1.105-.895-2-2-2h-1" />
        <rect
          x="6.25"
          y="1.25"
          width="5.5"
          height="3"
          rx="1"
          ry="1"
          stroke={props.secondaryfill ?? props.stroke ?? 'currentColor'}
        />
        <polyline
          points="6.25 10.25 8 12.25 11.75 7.25"
          stroke={props.secondaryfill ?? props.stroke ?? 'currentColor'}
        />
      </g>
    </svg>
  );
};

export default ClipboardCheckIcon;
