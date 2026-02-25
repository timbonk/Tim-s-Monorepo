interface RoundedStackCellProps {
  x: number;
  y: number;
  width: number;
  height: number;
  fill: string;
  opacity: number;
  isLastBar: boolean;
  isHorizontal: boolean;
}

export const RoundedStackCell = ({
  x,
  y,
  width,
  height,
  fill,
  opacity,
  isLastBar,
  isHorizontal,
}: RoundedStackCellProps) => {
  if (!isLastBar) {
    return <rect x={x} y={y} width={width} height={height} fill={fill} fillOpacity={opacity} />;
  }

  // Define minimum dimensions for rounded corners
  const MIN_DIMENSION = 4; // Minimum width/height needed for rounded corners
  const radius = 4; // Default radius

  if (isHorizontal) {
    const adjustedWidth = width !== 0 ? (width < MIN_DIMENSION ? MIN_DIMENSION : width) : 0;
    const adjustedX = width !== 0 ? (width < MIN_DIMENSION ? x + width - MIN_DIMENSION + 2 : x) : 0;

    // For horizontal bars - round the right side
    return (
      <path
        d={`
          M ${adjustedX},${y}
          L ${adjustedX + adjustedWidth - radius},${y}
          Q ${adjustedX + adjustedWidth},${y} ${adjustedX + adjustedWidth},${y + radius}
          L ${adjustedX + adjustedWidth},${y + height - radius}
          Q ${adjustedX + adjustedWidth},${y + height} ${adjustedX + adjustedWidth - radius},${y + height}
          L ${adjustedX},${y + height}
          Z
        `}
        fill={fill}
        fillOpacity={opacity}
      />
    );
  } else {
    const adjustedHeight = height !== 0 ? (height < MIN_DIMENSION ? MIN_DIMENSION : height) : 0;
    const adjustedY = height !== 0 ? (height < MIN_DIMENSION ? y + height - MIN_DIMENSION : y) : 0;

    // For vertical bars - round the top
    return (
      <path
        d={`
          M ${x},${adjustedY + radius}
          Q ${x},${adjustedY} ${x + radius},${adjustedY}
          L ${x + width - radius},${adjustedY}
          Q ${x + width},${adjustedY} ${x + width},${adjustedY + radius}
          L ${x + width},${adjustedY + adjustedHeight}
          L ${x},${adjustedY + adjustedHeight}
          Z
        `}
        fill={fill}
        fillOpacity={opacity}
      />
    );
  }
};
