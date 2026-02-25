import React, { useEffect, useRef, useState } from 'react';
import { EditorView, basicSetup } from 'codemirror';
import { EditorState, Extension } from '@codemirror/state';
import { python } from '@codemirror/lang-python';
import { json, jsonParseLinter } from '@codemirror/lang-json';
import { keymap } from '@codemirror/view';
import { indentWithTab } from '@codemirror/commands';
import { indentOnInput } from '@codemirror/language';
import { linter, lintGutter } from '@codemirror/lint';
import { jsonSchema } from 'codemirror-json-schema';
import { jsonSchemaMetaSchema } from './jsonSchemaMetaLinter';
import { unifiedMergeView, getChunks } from '@codemirror/merge';
import { JSONSchema7 } from 'json-schema';
import { getCodeMirrorTheme } from '@/components/theme';

interface CodeEditorProps {
  value: string;
  onChange: (value: string) => void;
  language?: 'python' | 'json' | 'json-schema';
  className?: string;
  placeholder?: string;
  disabled?: boolean;
  original?: string;
  onDiffResolved?: (finalValue: string) => void;
  customJSONSchema?: JSONSchema7;
}

const CodeEditor: React.FC<CodeEditorProps> = ({
  value,
  onChange,
  language = 'python',
  className = '',
  placeholder = 'Enter your code here...',
  disabled = false,
  original,
  onDiffResolved,
  customJSONSchema,
}) => {
  const editorRef = useRef<HTMLDivElement>(null);
  const editorViewRef = useRef<EditorView | null>(null);
  const prevLanguageRef = useRef(language);
  const prevDisabledRef = useRef(disabled);
  const prevRemainingRef = useRef<number | null>(null);

  // Create and initialize editor
  useEffect(() => {
    if (!editorRef.current) return;

    // Function to create the editor
    const createEditor = () => {
      // Clean up previous instance if it exists
      if (editorViewRef.current) {
        editorViewRef.current.destroy();
      }

      const languageExtensions: Extension[] = [];

      if (language === 'python') {
        languageExtensions.push(python());
      } else if (language === 'json') {
        languageExtensions.push(json(), linter(jsonParseLinter()), lintGutter());
        if (customJSONSchema) languageExtensions.push(jsonSchema(customJSONSchema));
      } else if (language === 'json-schema') {
        languageExtensions.push(
          json(),
          linter(jsonParseLinter()),
          lintGutter(),
          jsonSchema(jsonSchemaMetaSchema),
        );
      }

      // Tab keymap for indentation
      const tabKeymap = keymap.of([indentWithTab as any]);

      // Create editor state
      const state = EditorState.create({
        doc: value,
        extensions: [
          basicSetup,
          ...languageExtensions,
          ...(original ? [] : [indentOnInput()]),
          getCodeMirrorTheme(false),
          tabKeymap,
          EditorView.updateListener.of((update) => {
            if (update.changes) {
              const newValue = update.state.doc.toString();
              const previous = prevRemainingRef.current;
              const info = getChunks(update.state);
              const remaining = info ? info.chunks.length : 0;
              prevRemainingRef.current = remaining;

              if (previous !== null && previous > 0 && remaining === 0 && onDiffResolved) {
                onDiffResolved(newValue);
              } else {
                onChange(newValue);
              }
            }
          }),
          EditorView.editable.of(!disabled),
          // Editor layout and disabled state styles
          EditorView.theme({
            '&': { height: '100%', fontSize: '12px' },
            ...(disabled && {
              '&': { cursor: 'not-allowed' },
              '.cm-scroller': { cursor: 'not-allowed' },
              '.cm-content': { cursor: 'not-allowed' },
            }),
          }),
          EditorState.tabSize.of(2),
          ...(original
            ? [
                // @ts-ignore – missing types
                unifiedMergeView({
                  original,
                  highlightChanges: false,
                }) as Extension,
              ]
            : []),
        ],
      });

      // Remember selection if there was a previous editor
      let prevSelection = null;
      if (editorViewRef.current) {
        try {
          prevSelection = editorViewRef.current.state.selection;
        } catch (e) {
          // Ignore errors when getting selection
        }
      }

      // Ensure the reference still exists
      if (editorRef.current) {
        // Create editor view
        const view = new EditorView({
          state,
          parent: editorRef.current,
        });

        // Restore selection if possible
        if (prevSelection) {
          try {
            view.dispatch({ selection: prevSelection });
          } catch (e) {
            // Ignore errors when setting selection
          }
        }

        editorViewRef.current = view;
      }

      // Update refs
      prevLanguageRef.current = language;
      prevDisabledRef.current = disabled;
    };

    // Create the editor
    createEditor();

    return () => {
      if (editorViewRef.current) {
        editorViewRef.current.destroy();
      }
    };
  }, [language, disabled, original, customJSONSchema]);

  // Keep CodeMirror's document in sync with external `value`
  useEffect(() => {
    const view = editorViewRef.current;
    if (!view) return;

    const current = view.state.doc.toString();
    if (current === value) return;

    // Preserve selection while updating
    const selection = view.state.selection;
    view.dispatch({
      changes: { from: 0, to: current.length, insert: value },
    });
    try {
      if (selection.main.head < value.length) {
        view.dispatch({ selection });
      }
    } catch {}
  }, [value]);

  return (
    <div ref={editorRef} className={`h-full w-full overflow-auto bg-background ${className}`} />
  );
};

export default CodeEditor;
