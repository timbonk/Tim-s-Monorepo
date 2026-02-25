import { Fragment, useState } from 'react';
import { ChevronRight } from 'lucide-react';

type ObjectFormatterProps = {
  config: Record<string, any>;
  depth?: number;
  keysToDisplay?: string[];
  keysToHide?: string[];
  parentKey?: string;
};

// Dynamically format an object
const formatKey = (key: string): string => {
  // Split by underscore and space
  const words = key.split(/[_\s]+/);

  // Capitalize first word only, lowercase the rest
  return words
    .map((word, index) => {
      if (index === 0) {
        return word.charAt(0).toUpperCase() + word.slice(1).toLowerCase();
      }
      return word.toLowerCase();
    })
    .join(' ');
};

const ObjectFormatter = ({
  config,
  depth = 0,
  keysToDisplay,
  keysToHide,
  parentKey = '',
}: ObjectFormatterProps) => {
  const [expandedSections, setExpandedSections] = useState<Record<string, boolean>>({});

  if (!config || typeof config !== 'object') return null;

  const shouldDisplayKey = (key: string, parentKey?: string) => {
    const fullPath = parentKey ? `${parentKey}.${key}` : key;

    // If keysToDisplay is provided, only show keys that match the patterns
    if (keysToHide?.length) {
      return !keysToHide.some((pattern) => {
        // Check exact match with the full path (handles both top-level and nested paths)
        if (pattern === fullPath) return true;

        // Check if this key matches a top-level key to hide
        if (pattern === key && !parentKey) return true;

        // Check wildcard matches (*.keyName)
        if (pattern.startsWith('*.')) {
          const suffix = pattern.slice(2);
          return key === suffix || fullPath.endsWith(`.${suffix}`);
        }

        // Check if we're hiding a nested path and this is a parent of that path
        if (pattern.startsWith(`${fullPath}.`)) return false; // Don't hide parent of a nested path to hide

        // Check if this is a child of a path that should be hidden
        if (pattern.includes('.')) {
          const patternParts = pattern.split('.');
          const keyParts = fullPath.split('.');

          // If this is a deeper nested path than the pattern, check if the beginning matches
          if (keyParts.length > patternParts.length) {
            const keyPrefix = keyParts.slice(0, patternParts.length).join('.');
            return keyPrefix === pattern;
          }

          // If this is the exact path or a part of the pattern path
          return fullPath === pattern || pattern.startsWith(`${fullPath}.`);
        }

        return false;
      });
    }

    // If keysToDisplay is provided, only show keys that match the patterns
    if (keysToDisplay?.length) {
      return keysToDisplay.some(
        (pattern) => pattern === fullPath || pattern.startsWith(`${fullPath}.`),
      );
    }

    // If neither filter is provided, show all keys
    return true;
  };

  const formatValue = (value: any): string => {
    if (value === null || value === undefined) return 'N/A';
    if (typeof value === 'boolean') return value ? 'Yes' : 'No';
    if (typeof value === 'number') return value.toString();
    if (Array.isArray(value)) return `[${value.join(', ')}]`;
    if (typeof value === 'object') {
      try {
        return JSON.stringify(value, null, 2)
          .replace(/[{}"]/g, '') // Remove brackets and quotes
          .replace(/,\n/g, '\n') // Remove commas
          .split('\n')
          .map((line) => line.trim())
          .filter((line) => line)
          .join('\n'); // Single newline
      } catch {
        return 'Complex Object';
      }
    }
    return value.toString();
  };

  const renderArrayItem = (item: any, index: number, parentKey: string) => {
    if (typeof item === 'object' && item !== null) {
      const itemKey = `${parentKey}[${index}]`;
      const isExpanded = expandedSections[itemKey];

      return (
        <div key={index}>
          <div
            className="flex items-center cursor-pointer hover:bg-muted/50 py-0.5 pl-1 -ml-4"
            onClick={() =>
              setExpandedSections((prev) => ({
                ...prev,
                [itemKey]: !prev[itemKey],
              }))
            }
          >
            <ChevronRight
              className={`h-3 w-3 mr-0.5 transition-transform flex-shrink-0 ${isExpanded ? 'rotate-90' : ''}`}
            />
            <span className="text-sm font-medium ml-0.5">Item {index + 1}</span>
          </div>
          {isExpanded && (
            <div className="pl-3">
              {Object.entries(item)
                .filter(([key]) => shouldDisplayKey(`${parentKey}[${index}].${key}`))
                .map(([key, value]) => (
                  <div key={key} className="flex py-0.5">
                    <div className="text-sm font-medium">{formatKey(key)}: </div>
                    <div className="text-sm ml-1 text-placeholder">{formatValue(value)}</div>
                  </div>
                ))}
            </div>
          )}
        </div>
      );
    }

    return (
      <div key={index} className="flex py-0.5">
        <div className="text-sm font-medium">Item {index + 1}: </div>
        <div className="text-sm ml-1 text-placeholder">{formatValue(item)}</div>
      </div>
    );
  };

  return (
    <div className="ml-1">
      {Object.entries(config)
        .sort(([keyA], [keyB]) => keyA.localeCompare(keyB))
        .filter(([key]) => shouldDisplayKey(key))
        .map(([key, value]) => {
          const sectionKey = parentKey ? `${parentKey}.${key}` : key;
          const isExpanded = expandedSections[sectionKey];
          const isObject = typeof value === 'object' && value !== null;

          return (
            <Fragment key={key}>
              {isObject ? (
                <div>
                  <div
                    className="flex items-center cursor-pointer hover:bg-muted/50 py-0.5 pl-1 -ml-5"
                    onClick={() =>
                      setExpandedSections((prev) => ({
                        ...prev,
                        [sectionKey]: !prev[sectionKey],
                      }))
                    }
                  >
                    <ChevronRight
                      className={`h-3 w-3 mr-0.5 transition-transform flex-shrink-0 ${isExpanded ? 'rotate-90' : ''}`}
                    />
                    <span className="text-sm font-medium ml-0.5">{formatKey(key)}</span>
                  </div>
                  {isExpanded && (
                    <div className="pl-3">
                      {Array.isArray(value) ? (
                        value.map((item, i) =>
                          renderArrayItem(item, i, `${parentKey ? `${parentKey}.` : ''}${key}`),
                        )
                      ) : (
                        <ObjectFormatter
                          config={value}
                          depth={depth + 1}
                          keysToDisplay={keysToDisplay}
                          keysToHide={keysToHide}
                          parentKey={`${parentKey ? `${parentKey}.` : ''}${key}`}
                        />
                      )}
                    </div>
                  )}
                </div>
              ) : (
                <div className="flex py-0.5">
                  <div className="text-sm font-medium">{formatKey(key)}: </div>
                  <div className="text-sm ml-1 text-placeholder">{formatValue(value)}</div>
                </div>
              )}
            </Fragment>
          );
        })}
    </div>
  );
};

export default ObjectFormatter;
