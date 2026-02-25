import { DefaultReactSuggestionItem } from '@blocknote/react';

// Add this function (anywhere before your component)
export const getMentionMenuItems = (
  editor: any,
  mentionsList: string[],
): DefaultReactSuggestionItem[] => {
  return mentionsList.map((mention) => ({
    title: mention,
    group: 'Variables', // Add group header
    description: '', // Empty description
    icon: (
      <div
        style={{
          width: '18px',
          height: '18px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          backgroundColor: 'transparent',
          color: 'rgba(0, 255, 255, 0.9)',
          fontSize: '14px',
        }}
      >
        @
      </div>
    ),
    onItemClick: () => {
      editor.insertInlineContent([
        {
          type: 'mention',
          props: { mention },
        },
        ' ', // add a space after the mention
      ]);
    },
  }));
};
