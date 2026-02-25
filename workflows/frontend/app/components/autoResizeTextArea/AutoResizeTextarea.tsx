import React from 'react';

const AutoResizeTextarea: React.FC<React.TextareaHTMLAttributes<HTMLTextAreaElement>> = (props) => {
  const textareaRef = React.useRef<HTMLTextAreaElement>(null);

  const resizeTextarea = () => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = textareaRef.current.scrollHeight + 'px';
    }
  };

  React.useEffect(() => {
    resizeTextarea();
  }, [props.value]);

  return (
    <textarea
      {...props}
      ref={textareaRef}
      onInput={resizeTextarea}
      rows={1}
      style={{
        minHeight: '40px',
        backgroundColor: '#1E2022',
        color: '#FFFFFF',
        ...props.style,
      }}
    />
  );
};

export default AutoResizeTextarea;
