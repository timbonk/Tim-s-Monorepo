import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const ScrollTextIcon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 1.5, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 18}
      height={props.height ?? 18}
      viewBox="0 0 18 18"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>scroll-text</title>}
      <g
        fill="none"
        stroke={props.stroke ?? 'currentColor'}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
      >
        <path d="M14.75,15.75c.828,0,1.5-.672,1.5-1.5v-1c0-.276-.224-.5-.5-.5h-7.5c-.276,0-.5,.224-.5,.5v1c0,.828-.672,1.5-1.5,1.5h0c-.828,0-1.5-.672-1.5-1.5V3.75c0-.828-.672-1.5-1.5-1.5h0c-.828,0-1.5,.672-1.5,1.5v2c0,.552,.448,1,1,1h2" />
        <line x1="14.75" y1="15.75" x2="6.25" y2="15.75" />
        <path d="M3.25,2.25H12.75c.828,0,1.5,.672,1.5,1.5v6.5" />
        <line
          x1="7.5"
          y1="5.75"
          x2="11.5"
          y2="5.75"
          stroke={props.secondaryfill ?? props.stroke ?? 'currentColor'}
        />
        <line
          x1="7.5"
          y1="8.75"
          x2="11.5"
          y2="8.75"
          stroke={props.secondaryfill ?? props.stroke ?? 'currentColor'}
        />
      </g>
    </svg>
  );
};

export default ScrollTextIcon;
