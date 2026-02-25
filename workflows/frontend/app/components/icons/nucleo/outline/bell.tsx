import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const BellIcon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 1.2, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 20}
      height={props.height ?? 20}
      viewBox="0 0 12 12"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>bell</title>}
      <g
        fill="none"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
        stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
      >
        <path d="m10.75,8.25c-.828,0-1.5-.672-1.5-1.5v-2.75c0-1.795-1.455-3.25-3.25-3.25-1.795,0-3.25,1.455-3.25,3.25v2.75c0,.828-.672,1.5-1.5,1.5h9.5Z"></path>
        <path
          d="m6,12c1.105,0,2-.895,2-2h-4c0,1.105.895,2,2,2Z"
          fill={props.fill ?? '#202020'}
          strokeWidth={0}
          stroke="none"
        ></path>
      </g>
    </svg>
  );
};

export default BellIcon;
