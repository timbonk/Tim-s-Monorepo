import React from 'react';

const TypographyMuted = ({ children }: { children: React.ReactNode }) => {
  return <p className="text-sm text-muted-foreground">{children}</p>;
};

const TypographySmall = ({ children }: { children: React.ReactNode }) => {
  return <small className="text-sm font-medium leading-none">{children}</small>;
};

const TypographyLarge = ({ children }: { children: React.ReactNode }) => {
  return <div className="text-lg font-semibold">{children}</div>;
};

const TypographyLead = ({ children }: { children: React.ReactNode }) => {
  return <p className="text-xl text-muted-foreground">{children}</p>;
};

const TypographyInlineCode = ({ children }: { children: React.ReactNode }) => {
  return (
    <code className="relative rounded bg-muted px-[0.3rem] py-[0.2rem] font-mono text-sm font-semibold">
      {children}
    </code>
  );
};

const TypographyList = ({ children }: { children: React.ReactNode }) => {
  return <ul className="my-6 ml-6 list-disc [&>li]:mt-2">{children}</ul>;
};

const TypographyBlockquote = ({ children }: { children: React.ReactNode }) => {
  return <blockquote className="mt-6 border-l-2 pl-6 italic">{children}</blockquote>;
};

const TypographyP = ({ children }: { children: React.ReactNode }) => {
  return <p className="leading-7 [&:not(:first-child)]:mt-6">{children}</p>;
};

const TypographyH4 = ({ children }: { children: React.ReactNode }) => {
  return <h4 className="scroll-m-20 text-xl font-semibold tracking-tight">{children}</h4>;
};

const TypographyH3 = ({ children }: { children: React.ReactNode }) => {
  return <h3 className="scroll-m-20 text-2xl font-semibold tracking-tight">{children}</h3>;
};

const TypographyH2 = ({ children }: { children: React.ReactNode }) => {
  return (
    <h2 className="scroll-m-20 border-b pb-2 text-3xl font-semibold tracking-tight first:mt-0">
      {children}
    </h2>
  );
};

const TypographyH1 = ({ children }: { children: React.ReactNode }) => {
  return (
    <h1 className="scroll-m-20 text-4xl font-extrabold tracking-tight lg:text-5xl">{children}</h1>
  );
};

type TypographyProps = {
  type:
    | 'h1'
    | 'h2'
    | 'h3'
    | 'h4'
    | 'p'
    | 'blockquote'
    | 'list'
    | 'inlineCode'
    | 'lead'
    | 'large'
    | 'small'
    | 'muted';
  children: React.ReactNode;
};

const Typography = ({ type, children }: TypographyProps) => {
  switch (type) {
    case 'h1':
      return <TypographyH1>{children}</TypographyH1>;
    case 'h2':
      return <TypographyH2>{children}</TypographyH2>;
    case 'h3':
      return <TypographyH3>{children}</TypographyH3>;
    case 'h4':
      return <TypographyH4>{children}</TypographyH4>;
    case 'p':
      return <TypographyP>{children}</TypographyP>;
    case 'blockquote':
      return <TypographyBlockquote>{children}</TypographyBlockquote>;
    case 'list':
      return <TypographyList>{children}</TypographyList>;
    case 'inlineCode':
      return <TypographyInlineCode>{children}</TypographyInlineCode>;
    case 'lead':
      return <TypographyLead>{children}</TypographyLead>;
    case 'large':
      return <TypographyLarge>{children}</TypographyLarge>;
    case 'small':
      return <TypographySmall>{children}</TypographySmall>;
    case 'muted':
      return <TypographyMuted>{children}</TypographyMuted>;
    default:
      return null;
  }
};

export default Typography;
