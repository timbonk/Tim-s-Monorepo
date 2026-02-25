import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const NotebookIcon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 1.5, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 20}
      height={props.height ?? 20}
      viewBox="0 0 12 12"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>notebook</title>}
      <g
        fill="none"
        stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
      >
        <line x1="4.75" y1=".75" x2="4.75" y2="11.25"></line>
        <rect
          x=".75"
          y="1.75"
          width="10.5"
          height="8.5"
          rx="2"
          ry="2"
          transform="translate(12) rotate(90)"
        ></rect>
        <line x1=".75" y1="6" x2="1.75" y2="6"></line>
        <line x1=".75" y1="3.25" x2="1.75" y2="3.25"></line>
        <line x1=".75" y1="8.75" x2="1.75" y2="8.75"></line>
      </g>
    </svg>
  );
};

export default NotebookIcon;
