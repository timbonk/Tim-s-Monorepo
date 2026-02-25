'use client';

import React from 'react';
import { Input } from '@/components/ui/input';
import { getSchemaNodeAtPath } from '../schema/types';
import type { JsonSchemaNode } from '../schema/types';

interface DescriptionInputProps {
  schema: JsonSchemaNode;
  propName: string;
  propDef: JsonSchemaNode;
  parentPath: string[];
  pathKey: string;
  onSchemaChange: (newSchemaValue: string, skipRender?: boolean) => void;
}

const DescriptionInput = ({
  schema,
  propName,
  propDef,
  parentPath,
  pathKey,
  onSchemaChange,
}: DescriptionInputProps) => {
  const inputRef = React.useRef<HTMLInputElement>(null);
  const currentValueRef = React.useRef(propDef.description || '');
  const isFocusedRef = React.useRef(false);

  React.useEffect(() => {
    if (!isFocusedRef.current && inputRef.current) {
      const newValue = propDef.description || '';
      if (currentValueRef.current !== newValue) {
        currentValueRef.current = newValue;
        inputRef.current.value = newValue;
      }
    }
  }, [propDef.description]);

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    currentValueRef.current = e.target.value;
  };

  const handleFocus = () => {
    isFocusedRef.current = true;
  };

  const handleBlur = () => {
    isFocusedRef.current = false;
    const newValue = currentValueRef.current;
    const currentDescription = propDef.description || '';
    if (newValue === currentDescription) return;

    const newSchema: JsonSchemaNode = JSON.parse(JSON.stringify(schema));
    const target = getSchemaNodeAtPath(newSchema, parentPath);
    if (!target || !target[propName]) return;
    target[propName].description = newValue;

    onSchemaChange(JSON.stringify(newSchema, null, 2));
  };

  return (
    <Input
      ref={inputRef}
      key={pathKey}
      defaultValue={propDef.description || ''}
      className="h-8 text-xs"
      placeholder="Add a description..."
      onChange={handleChange}
      onFocus={handleFocus}
      onBlur={handleBlur}
    />
  );
};

export default DescriptionInput;
