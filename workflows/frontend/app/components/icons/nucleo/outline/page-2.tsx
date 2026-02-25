import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const Page2Icon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 1.5, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 20}
      height={props.height ?? 20}
      viewBox="0 0 12 12"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>page-2</title>}
      <g
        fill="none"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
        stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
      >
        <rect
          x=".75"
          y="1.75"
          width="10.5"
          height="8.5"
          rx="2"
          ry="2"
          transform="translate(0 12) rotate(-90)"
        ></rect>
        <line x1="4.25" y1="3.75" x2="7.75" y2="3.75"></line>
        <line x1="4.25" y1="6.25" x2="6" y2="6.25"></line>
      </g>
    </svg>
  );
};

export default Page2Icon;
