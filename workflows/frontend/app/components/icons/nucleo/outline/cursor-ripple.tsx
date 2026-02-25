import React, { SVGProps } from 'react';

/**
 * Note (albert): Wasn't able to find this from Nucleo so exported it from Vitor's Figma file.
 * I believe this is a simplifed 12px version of the 18px cursor-ripple Nucleo icon.
 */

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const CursorRippleIcon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 1.5, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 12}
      height={props.height ?? 12}
      viewBox="4 4 12 12"
      fill={fill}
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>cursor-ripple</title>}
      <g clipPath="url(#clip0_26434_411)">
        <path
          d="M14.9999 15L12.3369 12.337"
          stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
          strokeWidth={props.strokewidth ?? strokewidth}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M12.958 7.48C12.345 5.886 10.81 4.75 9 4.75C6.653 4.75 4.75 6.653 4.75 9C4.75 10.81 5.886 12.345 7.481 12.958"
          stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
          strokeWidth={props.strokewidth ?? strokewidth}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M9.53107 8.89001L14.4221 10.677C14.8691 10.84 14.8561 11.478 14.4031 11.623L12.2971 12.297L11.6231 14.403C11.4781 14.857 10.8411 14.87 10.6771 14.422L8.89007 9.53101C8.74407 9.13201 9.13207 8.74401 9.53107 8.89001Z"
          stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
          strokeWidth={props.strokewidth ?? strokewidth}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </g>
      <defs>
        <clipPath id="clip0_26434_411">
          <rect width="12" height="12" fill="white" transform="translate(4 4)" />
        </clipPath>
      </defs>
    </svg>
  );
};

export default CursorRippleIcon;
