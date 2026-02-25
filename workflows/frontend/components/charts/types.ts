export interface ShapeProps {
  x: number;
  y: number;
  width: number;
  height: number;
  fill: string;
  payload: {
    name: string;
    [key: string]: any;
  };
}

export interface ValueItem {
  key: string;
  id: string;
  value: number;
}
