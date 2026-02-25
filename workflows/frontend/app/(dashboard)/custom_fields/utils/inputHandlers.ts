import { CustomFieldScope } from '../types';

/**
 * Handles Enter key press for input fields
 */
export const handleEnterKeyPress = (
  event: React.KeyboardEvent<HTMLInputElement>,
  callback: () => void,
) => {
  if (event.key === 'Enter') {
    event.preventDefault();
    callback();
  }
};

/**
 * Creates a generic input change handler
 */
export const createInputChangeHandler =
  (setValue: (value: string) => void, clearError?: () => void) =>
  (event: React.ChangeEvent<HTMLInputElement>) => {
    setValue(event.target.value);
    if (clearError) {
      clearError();
    }
  };

/**
 * Creates a code editor change handler
 */
export const createCodeEditorChangeHandler =
  (setValue: (value: string) => void, clearError?: () => void) => (value: string) => {
    setValue(value);
    if (clearError) {
      clearError();
    }
  };

/**
 * Creates a scope selection change handler that resets dependent fields
 */
export const createScopeChangeHandler =
  (setSelectedScope: (scope: CustomFieldScope) => void, resetDependentFields: () => void) =>
  (value: CustomFieldScope) => {
    setSelectedScope(value);
    resetDependentFields();
  };

/**
 * Creates a generic setter function for React state
 */
export const createStateSetter =
  <T>(setter: React.Dispatch<React.SetStateAction<T>>) =>
  (value: T) =>
    setter(value);

/**
 * Creates a toggle handler for boolean states
 */
export const createToggleHandler =
  (currentValue: boolean, setter: (value: boolean) => void) => () => {
    setter(!currentValue);
  };
