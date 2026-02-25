import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const Sitemap3Icon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 2.25, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 20}
      height={props.height ?? 20}
      viewBox="0 0 18 18"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>sitemap-3</title>}
      <g
        fill={props.fill ?? fill}
        stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
      >
        <path d="M13.25,11.75v-1c0-1.105-.895-2-2-2h-2.25s-2.25,0-2.25,0c-1.105,0-2,.895-2,2v1"></path>
        <line x1="9" y1="6.25" x2="9" y2="8.75"></line>
        <circle cx="4.75" cy="14" r="2.25"></circle>
        <circle cx="9" cy="4" r="2.25"></circle>
        <circle cx="13.25" cy="14" r="2.25"></circle>
      </g>
    </svg>
  );
};

export default Sitemap3Icon;
