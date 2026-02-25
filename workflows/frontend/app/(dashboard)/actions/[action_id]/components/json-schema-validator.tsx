import { BodySmall } from '@/components/typography/brand';
import { Button } from '@/components/ui/button';
import { Separator } from '@/components/ui/separator';
import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';
import { ChevronDown, ChevronRight, Check, X } from 'lucide-react';
import { useState, useCallback, useEffect } from 'react';

interface JsonSchemaValidatorProps {
  value: string;
  onSave: (value: string) => void;
  className?: string;
  isDirty?: boolean;
  isValid?: boolean;
  onStateChange?: (state: { isDirty: boolean; isValid: boolean }) => void;
}

interface ValidationError {
  message: string;
  line?: number;
  column?: number;
}

interface JsonSchemaViewerProps {
  schema: string;
  className?: string;
}

interface SchemaProperty {
  name: string;
  type: string;
  description?: string;
  required: boolean;
  properties?: SchemaProperty[];
}

// PropertyItem component extracted to module level to prevent recreation on every render
const PropertyItem = ({ property, depth = 0 }: { property: SchemaProperty; depth?: number }) => {
  const [isExpanded, setIsExpanded] = useState(true); // All levels expanded by default

  const hasNestedProperties = property.properties && property.properties.length > 0;

  const handleToggleExpand = useCallback(() => {
    setIsExpanded((prev) => !prev);
  }, []);

  return (
    <div className={cn('space-y-1', depth > 0 && 'ml-4')}>
      <div className="flex items-start gap-2">
        {hasNestedProperties && (
          <button
            onClick={handleToggleExpand}
            className="text-muted-foreground hover:text-foreground transition-colors mt-0.5"
          >
            {isExpanded ? (
              <ChevronDown className="h-3 w-3" />
            ) : (
              <ChevronRight className="h-3 w-3" />
            )}
          </button>
        )}
        <div className="flex-1 min-w-0">
          <div className="flex items-baseline gap-2 flex-wrap">
            <BodySmall className="font-medium">{property.name}</BodySmall>
            <BodySmall isSecondary={true} className="text-xs">
              {typeof property.type === 'object' ? 'object' : property.type}
            </BodySmall>
            {property.required && (
              <Badge
                variant="outline"
                className="h-4 px-1 text-[10px] bg-red-500/10 text-red-500 border-red-500/20"
              >
                required
              </Badge>
            )}
          </div>
          {property.description && (
            <BodySmall isSecondary={true} className="mt-0.5 text-xs">
              {property.description}
            </BodySmall>
          )}
        </div>
      </div>
      {hasNestedProperties && isExpanded && (
        <div className="mt-2 space-y-2 border-l-2 border-primary/20 pl-3">
          {property.properties!.map((prop) => (
            <PropertyItem key={prop.name} property={prop} depth={depth + 1} />
          ))}
        </div>
      )}
    </div>
  );
};

export const JsonSchemaValidator = ({
  value,
  onSave,
  className,
  onStateChange,
}: JsonSchemaValidatorProps) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const [isValid, setIsValid] = useState<boolean | null>(null);
  const [error, setError] = useState<ValidationError | null>(null);
  const [isDirty, setIsDirty] = useState(false);
  const [currentValue, setCurrentValue] = useState(value);

  // Notify parent of state changes
  useEffect(() => {
    onStateChange?.({ isDirty, isValid: isValid === true });
  }, [isDirty, isValid, onStateChange]);

  const validateJsonSchema = useCallback((input: string) => {
    if (!input.trim()) {
      setError(null);
      setIsValid(true);
      return true;
    }

    try {
      const parsed = JSON.parse(input);

      // Basic schema validation
      if (typeof parsed !== 'object' || parsed === null) {
        setError({ message: 'Schema must be an object' });
        setIsValid(false);
        return false;
      }

      if (!('type' in parsed) && !('properties' in parsed)) {
        setError({
          message: 'Schema must have either "type" or "properties" field',
        });
        setIsValid(false);
        return false;
      }

      setError(null);
      setIsValid(true);
      return true;
    } catch (e) {
      // Parse JSON syntax errors to get line and column info
      const errorMessage = e instanceof Error ? e.message : 'Invalid JSON';
      const match = errorMessage.match(/at position (\d+)/);
      const position = match ? parseInt(match[1]) : null;

      let line = undefined;
      let column = undefined;

      if (position !== null) {
        const lines = input.slice(0, position).split('\n');
        line = lines.length;
        column = lines[lines.length - 1].length + 1;
      }

      setError({
        message: errorMessage.replace(/^SyntaxError: /, ''),
        line,
        column,
      });
      setIsValid(false);
      return false;
    }
  }, []);

  const handleChange = useCallback(
    (newValue: string) => {
      setCurrentValue(newValue);
      setIsDirty(true);
      validateJsonSchema(newValue);
    },
    [validateJsonSchema],
  );

  const handleInputChange = useCallback(
    (e: React.ChangeEvent<HTMLTextAreaElement>) => {
      handleChange(e.target.value);
    },
    [handleChange],
  );

  const handleSave = () => {
    if (isValid && isDirty) {
      onSave(currentValue);
      setIsDirty(false);
    }
  };

  // Validate initial value
  useEffect(() => {
    if (value) {
      setCurrentValue(value);
      validateJsonSchema(value);
    }
  }, [value, validateJsonSchema]);

  return (
    <div className="w-full">
      <textarea
        value={currentValue}
        onChange={handleInputChange}
        className={cn('w-full min-h-[200px] p-2 font-mono text-sm rounded border resize-y', {
          'border-red-500 focus:ring-red-500': isValid === false,
          'border-green-500 focus:ring-green-500': isValid === true,
          'border-gray-400': isValid === null,
        })}
        placeholder="Enter JSON schema..."
      />
      {error && (
        <div className="mt-2 text-sm text-red-500">
          <p className="font-medium">Error: {error.message}</p>
          {error.line && error.column && (
            <p className="mt-1">
              at line {error.line}, column {error.column}
            </p>
          )}
        </div>
      )}
    </div>
  );
};

export const JsonSchemaViewer = ({ schema, className }: JsonSchemaViewerProps) => {
  const [properties, setProperties] = useState<SchemaProperty[]>([]);
  const [error, setError] = useState<string | null>(null);

  const parseSchema = useCallback((schemaString: string) => {
    try {
      const parsed = JSON.parse(schemaString);

      const extractProperties = (
        obj: any,
        parentRequired: Set<string> = new Set(),
      ): SchemaProperty[] => {
        if (!obj.properties && !obj.items) return [];

        const requiredProps = new Set(obj.required || parentRequired);
        const props = obj.properties || (obj.items?.properties ? obj.items.properties : {});

        return Object.entries(props).map(([name, prop]: [string, any]) => {
          const propObj = prop as any;
          let type = propObj.type || 'object';
          let nestedProperties: SchemaProperty[] | undefined;

          // Handle arrays
          if (propObj.items) {
            if (propObj.items.type) {
              type = `${propObj.items.type}[]`;
            }
            // Nested arrays of objects
            if (propObj.items.properties) {
              nestedProperties = extractProperties(
                propObj.items,
                new Set(propObj.items.required || []),
              );
            }
          }
          // Handle nested objects
          else if (propObj.properties) {
            nestedProperties = extractProperties(propObj, new Set(propObj.required || []));
          }

          return {
            name,
            type,
            description: propObj.description,
            required: requiredProps.has(name),
            properties: nestedProperties,
          };
        });
      };

      const props = extractProperties(parsed);
      setProperties(props);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to parse schema');
      setProperties([]);
    }
  }, []);

  useEffect(() => {
    if (schema) {
      parseSchema(schema);
    }
  }, [schema, parseSchema]);

  if (error) {
    return (
      <div className="flex justify-center items-center h-full w-full p-32">
        <BodySmall isSecondary={true} className="text-center">
          Failed to parse schema: {error}
        </BodySmall>
      </div>
    );
  }

  if (properties.length === 0) {
    return (
      <div className="text-sm text-muted-foreground text-center py-2">No properties defined</div>
    );
  }

  return (
    <div className={cn('space-y-2', className)}>
      {properties.map((property, index) => (
        <div key={property.name}>
          <PropertyItem property={property} />
          {index < properties.length - 1 && <Separator className="my-2" />}
        </div>
      ))}
    </div>
  );
};
