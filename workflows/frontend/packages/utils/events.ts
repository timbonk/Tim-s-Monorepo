export const stopPropagation = <E extends React.UIEvent<Element>>(event: E) => {
  event.stopPropagation();
};

export const preventDefault = <E extends React.UIEvent<Element>>(event: E) => {
  event.preventDefault();
};

export const stopPropagationAndPreventDefault = <E extends React.UIEvent<Element>>(event: E) => {
  event.stopPropagation();
  event.preventDefault();
};

export const onEnter =
  (callback: (event: React.KeyboardEvent<Element>) => void) =>
  (event: React.KeyboardEvent<Element>) => {
    if (event.key === 'Enter') {
      callback(event);
    }
  };
