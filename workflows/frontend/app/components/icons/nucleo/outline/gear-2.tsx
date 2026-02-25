import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const Gear2Icon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 1.5, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 20}
      height={props.height ?? 20}
      viewBox="0 0 12 12"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>gear-2</title>}
      <g
        fill="none"
        stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
      >
        <line x1="4" y1="2.536" x2="6" y2="6"></line>
        <line x1="10" y1="6" x2="6" y2="6"></line>
        <line x1="4" y1="9.464" x2="6" y2="6"></line>
        <circle cx="6" cy="6" r="4"></circle>
        <line x1="6" y1=".75" x2="6" y2="2"></line>
        <line x1="3.375" y1="1.453" x2="4" y2="2.536"></line>
        <line x1="1.453" y1="3.375" x2="2.536" y2="4"></line>
        <line x1=".75" y1="6" x2="2" y2="6"></line>
        <line x1="1.453" y1="8.625" x2="2.536" y2="8"></line>
        <line x1="3.375" y1="10.547" x2="4" y2="9.464"></line>
        <line x1="6" y1="11.25" x2="6" y2="10"></line>
        <line x1="8.625" y1="10.547" x2="8" y2="9.464"></line>
        <line x1="10.547" y1="8.625" x2="9.464" y2="8"></line>
        <line x1="11.25" y1="6" x2="10" y2="6"></line>
        <line x1="10.547" y1="3.375" x2="9.464" y2="4"></line>
        <line x1="8.625" y1="1.453" x2="8" y2="2.536"></line>
      </g>
    </svg>
  );
};

export default Gear2Icon;
