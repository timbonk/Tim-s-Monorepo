import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  secondaryfill?: string;
  strokewidth?: number;
  title?: string;
  fill?: string;
};

const StickerSquareIcon = (props: IconProps) => {
  const { fill = 'none', strokewidth = 2.25, ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 20}
      height={props.height ?? 20}
      viewBox="0 0 18 18"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>sticker-square</title>}
      <g
        fill={props.fill ?? fill}
        stroke={props.secondaryfill ?? props.stroke ?? '#202020'}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={props.strokewidth ?? strokewidth}
      >
        <path d="M7.25,15.25c.828,0,1.5-.672,1.5-1.5v-3c0-1.105,.895-2,2-2h3c.828,0,1.5-.672,1.5-1.5"></path>
        <path d="M7.515,15.25h-2.765c-1.105,0-2-.895-2-2V4.75c0-1.105,.895-2,2-2H13.25c1.105,0,2,.895,2,2v2.765c0,1.591-.632,3.117-1.757,4.243l-1.735,1.735c-1.125,1.125-2.651,1.757-4.243,1.757Z"></path>
      </g>
    </svg>
  );
};

export default StickerSquareIcon;
