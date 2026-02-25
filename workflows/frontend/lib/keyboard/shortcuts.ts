import { useIsMac } from '@/hooks/use-platform';
import { useMemo } from 'react';

/**
 * Modifier keys for keyboard shortcuts
 */
export type ShortcutModifier = 'ctrl' | 'shift' | 'alt' | 'meta';

/**
 * Keyboard shortcut configuration
 */
export interface ShortcutConfig {
  key: string;
  ctrl?: boolean;
  shift?: boolean;
  alt?: boolean;
  meta?: boolean;
}

/**
 * Platform-specific modifier symbols
 */
const MAC_MODIFIERS: Record<ShortcutModifier, string> = {
  ctrl: '⌃',
  shift: '⇧',
  alt: '⌥',
  meta: '⌘',
};

const WINDOWS_MODIFIERS: Record<ShortcutModifier, string> = {
  ctrl: 'Ctrl',
  shift: 'Shift',
  alt: 'Alt',
  meta: 'Win',
};

/**
 * Hook to get platform-specific keyboard shortcut display text
 *
 * @param keyOrConfig - Either a simple key string (defaults to Cmd/Ctrl modifier) or a ShortcutConfig object
 * @returns Formatted shortcut string
 *
 * @example
 * // Simple usage (Cmd/Ctrl + key)
 * const shortcut = useKeyboardShortcut('k'); // "⌘K" or "Ctrl+K"
 *
 * @example
 * // Complex shortcuts with multiple modifiers
 * const shortcut = useKeyboardShortcut({ key: 'p', ctrl: true, shift: true }); // "⌘⇧P" or "Ctrl+Shift+P"
 * const shortcut = useKeyboardShortcut({ key: 'k', ctrl: true, alt: true }); // "⌘⌥K" or "Ctrl+Alt+K"
 *
 * @example
 * // Just a key without modifiers
 * const shortcut = useKeyboardShortcut({ key: 'Escape' }); // "Escape"
 */
export const useKeyboardShortcut = (keyOrConfig: string | ShortcutConfig): string => {
  const isMac = useIsMac();

  // Destructure config properties for stable dependency array
  const isString = typeof keyOrConfig === 'string';
  const configKey = !isString ? (keyOrConfig as ShortcutConfig).key : keyOrConfig;
  const configCtrl = !isString ? (keyOrConfig as ShortcutConfig).ctrl : undefined;
  const configShift = !isString ? (keyOrConfig as ShortcutConfig).shift : undefined;
  const configAlt = !isString ? (keyOrConfig as ShortcutConfig).alt : undefined;
  const configMeta = !isString ? (keyOrConfig as ShortcutConfig).meta : undefined;

  return useMemo(() => {
    // Handle simple string input (default to ctrl/cmd modifier)
    if (isString) {
      const modifier = isMac ? '⌘' : 'Ctrl+';
      return `${modifier}${configKey.toUpperCase()}`;
    }

    // Handle complex config with multiple modifiers
    const modifierSymbols = isMac ? MAC_MODIFIERS : WINDOWS_MODIFIERS;
    const separator = isMac ? '' : '+';

    const parts: string[] = [];

    // Add modifiers in standard order: Ctrl/Cmd, Alt, Shift
    if (configCtrl || configMeta) {
      parts.push(modifierSymbols[isMac ? 'meta' : 'ctrl']);
    }
    if (configAlt) {
      parts.push(modifierSymbols.alt);
    }
    if (configShift) {
      parts.push(modifierSymbols.shift);
    }

    // Add the key
    parts.push(configKey.toUpperCase());

    // Join with separator
    return parts.join(separator);
  }, [isMac, isString, configKey, configCtrl, configShift, configAlt, configMeta]);
};
