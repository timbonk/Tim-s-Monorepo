import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const GridLayoutIcon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 1.5, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 18}
      height={props.height ?? 18}
      viewBox="0 0 18 18"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>grid-layout</title>}
      <g
        fill="none"
        stroke={props.stroke ?? 'currentColor'}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
      >
        <rect
          x="2.75"
          y="2.75"
          width="4.5"
          height="3.5"
          rx="1"
          ry="1"
          stroke={props.secondaryfill ?? props.stroke ?? 'currentColor'}
        />
        <rect x="2.75" y="9.25" width="4.5" height="6" rx="1" ry="1" />
        <rect
          x="10.75"
          y="11.75"
          width="4.5"
          height="3.5"
          rx="1"
          ry="1"
          stroke={props.secondaryfill ?? props.stroke ?? 'currentColor'}
        />
        <rect x="10.75" y="2.75" width="4.5" height="6" rx="1" ry="1" />
      </g>
    </svg>
  );
};

export default GridLayoutIcon;
