import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const BarsFilterIcon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 1.5, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 20}
      height={props.height ?? 20}
      viewBox="0 0 12 12"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>bars-filter</title>}
      <g
        fill="none"
        stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
      >
        <line x1="0.75" y1="2.75" x2="11.25" y2="2.75"></line>
        <line x1="2.75" y1="6.25" x2="9.25" y2="6.25"></line>
        <line x1="4.75" y1="9.75" x2="7.25" y2="9.75"></line>
      </g>
    </svg>
  );
};

export default BarsFilterIcon;
