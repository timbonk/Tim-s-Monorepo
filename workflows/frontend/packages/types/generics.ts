// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type AnyFunction = (...args: any[]) => any | void;
export type Callable = AnyFunction;

export type AnyPrimitive = string | boolean | number | undefined | null | symbol;
