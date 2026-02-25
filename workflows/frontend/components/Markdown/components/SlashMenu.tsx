// Helper function to get icons for formatting items
export const getIconForFormatting = (title: string) => {
  // Create a styled icon container
  const IconContainer = ({ children }: { children: React.ReactNode }) => (
    <div
      style={{
        width: '18px',
        height: '18px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        backgroundColor: 'transparent', // Remove background
        color: 'rgba(255, 105, 180, 0.9)',
        fontSize: '14px',
      }}
    >
      {children}
    </div>
  );

  switch (title) {
    case 'Text':
      return <IconContainer>T</IconContainer>;
    case 'Heading 1':
      return <IconContainer>H1</IconContainer>;
    case 'Heading 2':
      return <IconContainer>H2</IconContainer>;
    case 'Heading 3':
      return <IconContainer>H3</IconContainer>;
    case 'Bullet List':
      return <IconContainer>•</IconContainer>;
    case 'Numbered List':
      return <IconContainer>#</IconContainer>;
    case 'Check List':
      return <IconContainer>✓</IconContainer>;
    case 'Quote':
      return <IconContainer>"</IconContainer>;
    case 'Code Block':
      return <IconContainer>&lt;&gt;</IconContainer>;
    case 'Comment':
      return <IconContainer>{'//'}</IconContainer>;
    default:
      return <IconContainer>{title.substring(0, 1)}</IconContainer>;
  }
};
