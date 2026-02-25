'use client';

import React, { useCallback } from 'react';
import { BodySmall } from '@/components/typography/brand';
import { Button } from '@/components/ui/button';
import { ChevronDown, ChevronRight, Plus, X } from 'lucide-react';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import DescriptionInput from '../inputs/DescriptionInput';
import { PropertyList } from './PropertyList';
import { JSON_SCHEMA_TYPES } from './types';
import type { PropertyRowProps, JsonSchemaNode } from './types';

export const PropertyRow = React.memo<PropertyRowProps>(
  ({
    propName,
    propDef,
    parentPath,
    fullPath,
    pathKey,
    isExpanded,
    hasNestedProperties,
    displayType,
    required,
    schema,
    expanded,
    setSchemaValue,
    handleToggleExpand,
    handleAddChild,
    handleRemoveProperty,
    handleRenameProperty,
    handleTypeChange,
    handleToggleRequired,
    requiredFields,
  }) => {
    const handleTypeChangeLocal = useCallback(
      (val: string) => {
        handleTypeChange(val, parentPath.join('.'), propName);
      },
      [handleTypeChange, parentPath, propName],
    );

    return (
      <div className="space-y-2">
        <div className="group p-3.5 border border-border/40 rounded-lg space-y-2.5 bg-background hover:border-border transition-colors shadow-sm">
          {/* Top row: expand toggle, name, type, actions */}
          <div className="flex items-center gap-2">
            {hasNestedProperties && (
              <button
                type="button"
                data-pathkey={pathKey}
                onClick={handleToggleExpand}
                className="text-muted-foreground hover:text-foreground transition-colors"
                aria-label={isExpanded ? 'Collapse' : 'Expand'}
              >
                {isExpanded ? (
                  <ChevronDown className="h-4 w-4" />
                ) : (
                  <ChevronRight className="h-4 w-4" />
                )}
              </button>
            )}
            <Input
              defaultValue={propName}
              data-parentpath={parentPath.join('.')}
              data-oldname={propName}
              onBlur={handleRenameProperty}
              className="flex-1 h-8 text-sm font-medium"
              placeholder="field_name"
            />
            <Select value={displayType} onValueChange={handleTypeChangeLocal}>
              <SelectTrigger className="h-8 w-[120px] text-xs">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {JSON_SCHEMA_TYPES.map((type) => (
                  <SelectItem key={type.value} value={type.value}>
                    {type.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <div className="ml-auto flex items-center gap-1.5">
              {displayType === 'object' && (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  className="h-8 px-2 text-xs opacity-60 group-hover:opacity-100"
                  data-fullpath={fullPath.join('.')}
                  onClick={handleAddChild}
                >
                  <Plus className="h-3 w-3 mr-1" />
                  Add
                </Button>
              )}
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="h-8 w-8 p-0 opacity-0 group-hover:opacity-100 transition-opacity text-muted-foreground hover:text-destructive"
                data-parentpath={parentPath.join('.')}
                data-propname={propName}
                onClick={handleRemoveProperty}
              >
                <X className="h-3.5 w-3.5" />
              </Button>
            </div>
          </div>

          {/* Second row: description and required checkbox */}
          <div className="flex items-center gap-3">
            <div className="flex-1">
              <DescriptionInput
                schema={schema}
                propName={propName}
                propDef={propDef}
                parentPath={parentPath}
                pathKey={pathKey}
                onSchemaChange={setSchemaValue}
              />
            </div>
            <label className="flex items-center gap-2 text-xs cursor-pointer group/checkbox">
              <input
                type="checkbox"
                checked={required.has(propName)}
                data-parentpath={parentPath.join('.')}
                data-propname={propName}
                onChange={handleToggleRequired}
                className="rounded border-muted-foreground/30 text-primary focus:ring-primary"
              />
              <BodySmall className="text-muted-foreground group-hover/checkbox:text-foreground transition-colors">
                Required field
              </BodySmall>
            </label>
          </div>

          {hasNestedProperties && isExpanded && (
            <div className="ml-6 pl-4 border-l-2 border-primary/20 space-y-2">
              <PropertyList
                properties={propDef.properties!}
                requiredFields={propDef.required || []}
                parentPath={fullPath}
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
          )}
        </div>
      </div>
    );
  },
);

PropertyRow.displayName = 'PropertyRow';
