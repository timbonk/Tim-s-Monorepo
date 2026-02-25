import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const Sparkle2Icon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 2.25, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 20}
      height={props.height ?? 20}
      viewBox="0 0 18 18"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>sparkle-2</title>}
      <g
        fill="none"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
        stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
      >
        <path
          d="M4.75 10.25L5.35 12.65L7.75 13.25L5.35 13.85L4.75 16.25L4.15 13.85L1.75 13.25L4.15 12.65L4.75 10.25Z"
          fill={props.fill ?? '#202020'}
        ></path>
        <path
          d="M11.25 1.75L12.667 5.33301L16.25 6.75L12.667 8.16699L11.25 11.75L9.833 8.16699L6.25 6.75L9.833 5.33301L11.25 1.75Z"
          fill="none"
        ></path>
      </g>
    </svg>
  );
};

export default Sparkle2Icon;
