'use client';

import React, { useCallback, useMemo } from 'react';
import { BodySmall } from '@/components/typography/brand';
import { Blocks, X } from 'lucide-react';
import { PropertyList } from './PropertyList';
import { getSchemaNodeAtPath, getSchemaParentAtPath } from './types';
import type { SchemaBuilderProps, JsonSchemaNode } from './types';

export const SchemaBuilder = ({
  schemaValue,
  setSchemaValue,
  expanded,
  setExpanded,
}: SchemaBuilderProps) => {
  const parsed = useMemo(() => {
    if (!schemaValue?.trim()) return { ok: true as const, schema: null as null | JsonSchemaNode };
    try {
      const s = JSON.parse(schemaValue) as JsonSchemaNode;
      return { ok: true as const, schema: s };
    } catch {
      return { ok: false as const, schema: null };
    }
  }, [schemaValue]);

  // Safe schema parser for handlers - prevents crashes if schema becomes invalid mid-operation
  const safeParseSchema = useCallback((): JsonSchemaNode | null => {
    try {
      return JSON.parse(String(schemaValue || '{"type":"object","properties":{}}'));
    } catch (error) {
      console.error('Schema parsing failed in handler:', error);
      return null;
    }
  }, [schemaValue]);

  const handleToggleExpand = useCallback(
    (e: React.MouseEvent<HTMLButtonElement>) => {
      const key = (e.currentTarget as HTMLButtonElement).dataset.pathkey;
      if (!key) return;
      const next = new Set(expanded);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      setExpanded(next);
    },
    [expanded, setExpanded],
  );

  const handleAddChild = useCallback(
    (e: React.MouseEvent<HTMLButtonElement>) => {
      const path = (e.currentTarget as HTMLButtonElement).dataset.fullpath;
      if (!path) return;
      const newSchema = safeParseSchema();
      if (!newSchema) return; // Schema invalid, abort silently
      const pathArr = path.split('.').filter(Boolean);
      const target = getSchemaNodeAtPath(newSchema, pathArr);
      const newChildName = `child_${Object.keys(target || {}).length + 1}`;
      if (target) {
        target[newChildName] = { type: 'string', description: '' };
      }
      const key = pathArr.join('.');
      const nextExpanded = new Set(expanded);
      nextExpanded.add(key);
      setExpanded(nextExpanded);
      setSchemaValue(JSON.stringify(newSchema, null, 2));
    },
    [safeParseSchema, expanded, setExpanded, setSchemaValue],
  );

  const handleRemoveProperty = useCallback(
    (e: React.MouseEvent<HTMLButtonElement>) => {
      const parentPath = (e.currentTarget as HTMLButtonElement).dataset.parentpath || '';
      const name = (e.currentTarget as HTMLButtonElement).dataset.propname || '';
      const newSchema = safeParseSchema();
      if (!newSchema) return; // Schema invalid, abort silently
      const parentArr = parentPath ? parentPath.split('.') : [];
      const target = getSchemaNodeAtPath(newSchema, parentArr);
      if (target) {
        delete target[name];
      }
      setSchemaValue(JSON.stringify(newSchema, null, 2));
    },
    [safeParseSchema, setSchemaValue],
  );

  const handleRenameProperty = useCallback(
    (e: React.FocusEvent<HTMLInputElement>) => {
      const parentPath = (e.currentTarget as HTMLInputElement).dataset.parentpath || '';
      const oldName = (e.currentTarget as HTMLInputElement).dataset.oldname || '';
      const newName = ((e.currentTarget as HTMLInputElement).value || '').trim();
      if (!oldName || !newName || newName === oldName) return;
      const newSchema = safeParseSchema();
      if (!newSchema) return; // Schema invalid, abort silently
      const parentArr = parentPath ? parentPath.split('.') : [];
      const targetParent = getSchemaParentAtPath(newSchema, parentArr);
      if (!targetParent) return;
      const props = targetParent.properties || {};
      if (props[newName] && newName !== oldName) return; // avoid overwrite of existing
      const entries = Object.entries(props);
      const rebuilt = entries.map(([k, v]) => (k === oldName ? [newName, v] : [k, v]));
      targetParent.properties = Object.fromEntries(rebuilt) as Record<string, JsonSchemaNode>;
      setSchemaValue(JSON.stringify(newSchema, null, 2));
    },
    [safeParseSchema, setSchemaValue],
  );

  const handleTypeChange = useCallback(
    (value: string, parentPath: string, propName: string) => {
      const newSchema = safeParseSchema();
      if (!newSchema) return; // Schema invalid, abort silently
      const parentArr = parentPath ? parentPath.split('.') : [];
      const target = getSchemaNodeAtPath(newSchema, parentArr);
      if (!target) return;
      if (value === 'object') {
        target[propName] = {
          ...target[propName],
          type: 'object',
          properties: target[propName]?.properties || {},
        };
      } else {
        delete target[propName]?.properties;
        target[propName] = { ...target[propName], type: value };
      }
      setSchemaValue(JSON.stringify(newSchema, null, 2));
    },
    [safeParseSchema, setSchemaValue],
  );

  const handleToggleRequired = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const parentPath = (e.currentTarget as HTMLInputElement).dataset.parentpath || '';
      const propName = (e.currentTarget as HTMLInputElement).dataset.propname || '';
      const newSchema = safeParseSchema();
      if (!newSchema) return; // Schema invalid, abort silently
      const arr = parentPath ? parentPath.split('.') : [];
      const targetParent = getSchemaParentAtPath(newSchema, arr);
      if (!targetParent) return;
      const reqArray: string[] = targetParent.required || [];
      if (e.target.checked) targetParent.required = [...reqArray, propName];
      else targetParent.required = reqArray.filter((r: string) => r !== propName);
      setSchemaValue(JSON.stringify(newSchema, null, 2));
    },
    [safeParseSchema, setSchemaValue],
  );

  if (!schemaValue?.trim()) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[240px] text-center space-y-3 p-4">
        <div className="w-16 h-16 rounded-full bg-primary/10 flex items-center justify-center">
          <Blocks className="h-8 w-8 text-primary/60" />
        </div>
        <div>
          <BodySmall className="font-medium">No fields yet</BodySmall>
          <BodySmall isSecondary={true} className="text-xs mt-1">
            Click "Add Field" to start building
          </BodySmall>
        </div>
      </div>
    );
  }

  if (!parsed.ok) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[240px] text-center space-y-2 p-4">
        <div className="w-12 h-12 rounded-full bg-destructive/10 flex items-center justify-center">
          <X className="h-6 w-6 text-destructive/60" />
        </div>
        <BodySmall className="text-destructive font-medium">Invalid JSON format</BodySmall>
        <BodySmall isSecondary={true} className="text-xs">
          Fix the JSON to continue building
        </BodySmall>
      </div>
    );
  }

  const schema = (parsed.schema || { properties: {} }) as JsonSchemaNode;

  return (
    <div className="p-4">
      <PropertyList
        properties={schema.properties || {}}
        requiredFields={schema.required || []}
        schema={schema}
        expanded={expanded}
        setSchemaValue={setSchemaValue}
        handleToggleExpand={handleToggleExpand}
        handleAddChild={handleAddChild}
        handleRemoveProperty={handleRemoveProperty}
        handleRenameProperty={handleRenameProperty}
        handleTypeChange={handleTypeChange}
        handleToggleRequired={handleToggleRequired}
      />
    </div>
  );
};
