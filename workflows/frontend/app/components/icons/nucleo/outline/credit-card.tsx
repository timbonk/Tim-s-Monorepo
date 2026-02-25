import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const CreditCardIcon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 1.5, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 20}
      height={props.height ?? 20}
      viewBox="0 0 12 12"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>credit-card</title>}
      <g
        fill={props.fill ?? fill}
        stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
      >
        <line x1=".75" y1="4.75" x2="11.25" y2="4.75"></line>
        <line x1="6.75" y1="7.75" x2="8.75" y2="7.75"></line>
        <rect x=".75" y="1.75" width="10.5" height="8.5" rx="2" ry="2"></rect>
      </g>
    </svg>
  );
};

export default CreditCardIcon;
