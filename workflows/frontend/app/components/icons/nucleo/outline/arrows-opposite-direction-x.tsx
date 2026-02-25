import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const ArrowsOppositeDirectionXIcon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 1.5, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 20}
      height={props.height ?? 20}
      viewBox="0 0 12 12"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>arrows-opposite-direction-x</title>}
      <g
        fill="none"
        stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
      >
        <line x1="5.25" y1="8.25" x2="11" y2="8.25"></line>
        <polyline points="8.75 5.75 11.25 8.25 8.75 10.75"></polyline>
        <line x1="6.75" y1="3.75" x2="1" y2="3.75"></line>
        <polyline points="3.25 1.25 .75 3.75 3.25 6.25"></polyline>
      </g>
    </svg>
  );
};

export default ArrowsOppositeDirectionXIcon;
