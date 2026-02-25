'use client';

import React, { useMemo } from 'react';
import { PropertyRow } from './PropertyRow';
import type { PropertyListProps, JsonSchemaNode } from './types';

export const PropertyList = React.memo<PropertyListProps>(
  ({
    properties,
    requiredFields,
    parentPath = [],
    schema,
    expanded,
    setSchemaValue,
    handleToggleExpand,
    handleAddChild,
    handleRemoveProperty,
    handleRenameProperty,
    handleTypeChange,
    handleToggleRequired,
  }) => {
    // Memoize Set creation to enable proper React.memo optimization
    const required = useMemo(() => new Set(requiredFields), [requiredFields]);

    return (
      <div className="space-y-3">
        {Object.entries(properties).map(([propName, propDef]) => {
          const fullPath = [...parentPath, propName];
          const pathKey = fullPath.join('.');
          const isExpanded = expanded.has(pathKey);
          const hasNestedProperties = !!(
            propDef.properties && Object.keys(propDef.properties).length > 0
          );
          const displayType = hasNestedProperties ? 'object' : propDef.type || 'string';

          return (
            <PropertyRow
              key={pathKey}
              propName={propName}
              propDef={propDef}
              parentPath={parentPath}
              fullPath={fullPath}
              pathKey={pathKey}
              isExpanded={isExpanded}
              hasNestedProperties={hasNestedProperties}
              displayType={displayType}
              required={required}
              schema={schema}
              expanded={expanded}
              setSchemaValue={setSchemaValue}
              handleToggleExpand={handleToggleExpand}
              handleAddChild={handleAddChild}
              handleRemoveProperty={handleRemoveProperty}
              handleRenameProperty={handleRenameProperty}
              handleTypeChange={handleTypeChange}
              handleToggleRequired={handleToggleRequired}
              requiredFields={requiredFields}
            />
          );
        })}
      </div>
    );
  },
);

PropertyList.displayName = 'PropertyList';
