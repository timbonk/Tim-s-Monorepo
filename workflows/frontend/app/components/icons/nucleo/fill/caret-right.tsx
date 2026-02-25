import React, { SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & {
  title?: string;
  fill?: string;
};

const CaretRightIcon = (props: IconProps) => {
  const { fill = '#202020', ...restProps } = props;
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={props.width ?? 12}
      height={props.height ?? 12}
      viewBox="0 0 12 12"
      {...restProps}
    >
      {props.title ? <title>{props.title}</title> : <title>caret-right</title>}
      <g fill={props.fill ?? fill}>
        <path
          d="m9.479,4.752L4.832,1.653c-.459-.307-1.049-.336-1.54-.074-.488.261-.792.768-.792,1.322v6.197c0,.554.304,1.061.792,1.322.223.119.466.178.708.178.291,0,.581-.085.832-.252l4.647-3.099c.418-.279.668-.746.668-1.248s-.25-.969-.668-1.248Z"
          strokeWidth="0"
        ></path>
      </g>
    </svg>
  );
};

export default CaretRightIcon;
