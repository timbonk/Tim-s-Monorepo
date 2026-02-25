import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const ButtonIcon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 2.25, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 20}
      height={props.height ?? 20}
      viewBox="0 0 18 18"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>button</title>}
      <g
        fill="none"
        stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
      >
        <path d="M16.25 8.3834V5.75C16.25 4.646 15.355 3.75 14.25 3.75H3.75C2.645 3.75 1.75 4.646 1.75 5.75V9.25C1.75 10.354 2.645 11.25 3.75 11.25H6.8982"></path>
        <path d="M9.93398 9.27L16.788 11.774C17.077 11.88 17.068 12.291 16.776 12.385L13.639 13.389L12.635 16.526C12.541 16.819 12.13 16.827 12.024 16.538L9.51998 9.684C9.42598 9.426 9.67598 9.176 9.93398 9.27Z"></path>
      </g>
    </svg>
  );
};

export default ButtonIcon;
