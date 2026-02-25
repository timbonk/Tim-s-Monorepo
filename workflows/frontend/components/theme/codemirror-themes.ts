import { EditorView } from '@codemirror/view';
import { Extension } from '@codemirror/state';

export const codeMirrorLightTheme: Extension = EditorView.theme(
  {
    '&': {
      backgroundColor: 'var(--color-background-secondary)',
      color: 'var(--color-primary)',
    },
    '.cm-scroller': {
      fontFamily: 'monospace',
    },
    '.cm-content': {
      caretColor: 'var(--color-primary)',
    },
    '.cm-gutters': {
      backgroundColor: 'transparent',
      color: 'var(--color-secondary)',
      border: 'none',
    },
    '.cm-activeLine': {
      backgroundColor: 'rgba(23, 23, 23, 0.04)',
    },
    '.cm-activeLineGutter': {
      backgroundColor: 'rgba(23, 23, 23, 0.04)',
    },
    '.cm-selectionBackground': {
      backgroundColor: 'rgba(23, 23, 23, 0.1) !important',
    },
    '&.cm-focused .cm-selectionBackground': {
      backgroundColor: 'rgba(23, 23, 23, 0.15) !important',
    },
    '.cm-cursor': {
      borderLeftColor: 'var(--color-primary)',
    },
  },
  { dark: false },
);

export const getCodeMirrorTheme = (_isDark?: boolean): Extension => {
  return codeMirrorLightTheme;
};
