import { DataInput } from '../../../types';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { useState, useEffect } from 'react';
import { toast } from 'sonner';

interface DataInputDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSubmit: (dataInput: DataInput) => void;
  initialData?: DataInput;
}

export const DataInputDialog = ({
  open,
  onOpenChange,
  onSubmit,
  initialData,
}: DataInputDialogProps) => {
  const [dataInput, setDataInput] = useState<DataInput>(
    () =>
      initialData || {
        format: 'text',
        name: '',
        description: '',
        optional: false,
        fetch_from_store: false,
      },
  );

  const [jsonError, setJsonError] = useState<string>('');

  // Reset form when dialog opens with new initialData
  useEffect(() => {
    if (open && initialData) {
      setDataInput(initialData);
    } else if (!open) {
      setDataInput({
        format: 'text',
        name: '',
        description: '',
        optional: false,
        fetch_from_store: false,
      });
      setJsonError('');
    }
  }, [open, initialData]);

  const validateAndSave = () => {
    if (dataInput.format === 'object') {
      try {
        const schemaString = dataInput.json_schema
          ? JSON.stringify(dataInput.json_schema, null, 2)
          : '';
        if (!schemaString.trim()) {
          setJsonError('JSON schema is required for object type');
          return;
        }
        // Validate the schema by parsing it
        JSON.parse(schemaString);
        onSubmit(dataInput);
        onOpenChange(false);
        resetForm();
      } catch (error) {
        setJsonError('Invalid JSON schema');
        return;
      }
    } else {
      onSubmit(dataInput);
      onOpenChange(false);
      resetForm();
    }
  };

  const resetForm = () => {
    setDataInput({
      format: 'text',
      name: '',
      description: '',
      optional: false,
      fetch_from_store: false,
    });
    setJsonError('');
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Add Data Input</DialogTitle>
          <DialogDescription>
            Define the data that needs to be collected for this action
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="format">Format</Label>
            <Select
              value={dataInput.format}
              onValueChange={(value) =>
                setDataInput({
                  ...dataInput,
                  format: value as DataInput['format'],
                })
              }
            >
              <SelectTrigger id="format">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="text">Text</SelectItem>
                <SelectItem value="number">Number</SelectItem>
                <SelectItem value="boolean">Boolean</SelectItem>
                <SelectItem value="object">Object</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="input-name">Name</Label>
            <Input
              id="input-name"
              value={dataInput.name}
              onChange={(e) => setDataInput({ ...dataInput, name: e.target.value })}
              placeholder="e.g., Transaction ID"
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="input-description">Description</Label>
            <Textarea
              id="input-description"
              value={dataInput.description}
              onChange={(e) => setDataInput({ ...dataInput, description: e.target.value })}
              placeholder="Definition of data required so AI knows how to collect it"
            />
          </div>
          {dataInput.format === 'object' && (
            <div className="space-y-2">
              <Label htmlFor="json-schema">
                JSON Schema
                <span className="text-sm text-gray-500 ml-1">(Required)</span>
              </Label>
              <Textarea
                id="json-schema"
                value={dataInput.json_schema ? JSON.stringify(dataInput.json_schema, null, 2) : ''}
                onChange={(e) => {
                  try {
                    const parsedSchema = e.target.value ? JSON.parse(e.target.value) : undefined;
                    setDataInput({
                      ...dataInput,
                      json_schema: parsedSchema,
                    });
                    setJsonError('');
                  } catch (error) {
                    setJsonError('Invalid JSON schema');
                  }
                }}
                placeholder="Enter a valid JSON schema"
                className={jsonError ? 'border-red-500' : ''}
                rows={5}
              />
              {jsonError && <p className="text-sm text-red-500 mt-1">{jsonError}</p>}
            </div>
          )}
          <div className="flex flex-col gap-4">
            <div className="flex items-center space-x-2">
              <input
                type="checkbox"
                id="optional"
                checked={dataInput.optional}
                onChange={(e) =>
                  setDataInput({
                    ...dataInput,
                    optional: e.target.checked,
                  })
                }
                className="h-4 w-4 rounded border-border"
              />
              <Label htmlFor="optional">Optional input</Label>
            </div>
            <div className="flex items-center space-x-2">
              <input
                type="checkbox"
                id="fetch_from_store"
                checked={dataInput.fetch_from_store}
                onChange={(e) =>
                  setDataInput({
                    ...dataInput,
                    fetch_from_store: e.target.checked,
                  })
                }
                className="h-4 w-4 rounded border-border"
              />
              <Label htmlFor="fetch_from_store">Fetch from store</Label>
            </div>
          </div>
        </div>
        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => {
              onOpenChange(false);
              resetForm();
            }}
          >
            Cancel
          </Button>
          <Button onClick={validateAndSave}>Save</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
