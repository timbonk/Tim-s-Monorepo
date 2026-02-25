'use client';

import { Button } from '@/components/ui/button';
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { cn } from '@/lib/utils';
import { Plus, Trash2, GripVertical, ChevronDown } from 'lucide-react';
import { useState } from 'react';

enum VariableType {
  Single = 'Single',
  List = 'List',
  Map = 'Map',
}

interface Variable {
  id: string;
  name: string;
  type: VariableType;
  values: { key?: string; value: string }[];
  isOpen?: boolean;
}

const DynamicVariables = () => {
  const [variables, setVariables] = useState<Variable[]>([
    {
      id: '1',
      name: 'Name',
      type: VariableType.Map,
      values: [
        { key: 'a', value: '' },
        { key: 'd', value: '' },
      ],
      isOpen: true,
    },
    {
      id: '2',
      name: 'Age',
      type: VariableType.Map,
      values: [{ key: '', value: '' }],
      isOpen: false,
    },
  ]);
  const [isDirty, setIsDirty] = useState(false);

  const addVariable = () => {
    const newVariable = {
      id: Math.random().toString(36).substr(2, 9),
      name: '',
      type: VariableType.Single,
      values: [{ value: '' }],
      isOpen: false,
    };
    setVariables([...variables, newVariable]);
    setIsDirty(true);
  };

  const removeVariable = (id: string) => {
    setVariables(variables.filter((v) => v.id !== id));
    setIsDirty(true);
  };

  const updateVariableName = (id: string, name: string) => {
    setVariables(variables.map((v) => (v.id === id ? { ...v, name } : v)));
    setIsDirty(true);
  };

  const updateVariableType = (id: string, type: VariableType) => {
    setVariables(
      variables.map((v) =>
        v.id === id
          ? {
              ...v,
              type,
              values:
                type === VariableType.Single
                  ? [{ value: v.values[0]?.value || '' }]
                  : type === VariableType.List
                    ? [{ value: '' }]
                    : [{ key: '', value: '' }],
              isOpen: type !== VariableType.Single,
            }
          : v,
      ),
    );
    setIsDirty(true);
  };

  const updateValue = (
    variableId: string,
    index: number,
    value: string,
    isKey: boolean = false,
  ) => {
    setVariables(
      variables.map((v) => {
        if (v.id === variableId) {
          const newValues = [...v.values];
          if (isKey) {
            newValues[index] = { ...newValues[index], key: value };
          } else {
            newValues[index] = { ...newValues[index], value };
          }
          return { ...v, values: newValues };
        }
        return v;
      }),
    );
    setIsDirty(true);
  };

  const addValue = (variableId: string) => {
    setVariables(
      variables.map((v) => {
        if (v.id === variableId) {
          const newValue = v.type === VariableType.Map ? { key: '', value: '' } : { value: '' };
          return { ...v, values: [...v.values, newValue] };
        }
        return v;
      }),
    );
    setIsDirty(true);
  };

  const removeValue = (variableId: string, index: number) => {
    setVariables(
      variables.map((v) => {
        if (v.id === variableId && v.values.length > 1) {
          const newValues = v.values.filter((_, i) => i !== index);
          return { ...v, values: newValues };
        }
        return v;
      }),
    );
    setIsDirty(true);
  };

  const handleSave = () => {
    setIsDirty(false);
  };

  const handleDiscard = () => {
    setVariables([
      {
        id: '1',
        name: 'Name',
        type: VariableType.Map,
        values: [
          { key: 'a', value: '' },
          { key: 'd', value: '' },
        ],
        isOpen: true,
      },
      {
        id: '2',
        name: 'Age',
        type: VariableType.Map,
        values: [{ key: '', value: '' }],
        isOpen: false,
      },
    ]);
    setIsDirty(false);
  };

  const toggleCollapsible = (id: string) => {
    setVariables(variables.map((v) => (v.id === id ? { ...v, isOpen: !v.isOpen } : v)));
  };

  return (
    <div className="w-full text-primary space-y-8">
      <div className="flex justify-between items-center mb-6">
        <div className="space-y-2">
          <h2 className="text-2xl font-semibold">Dynamic Variables</h2>
          <p className="text-secondary text-lg">
            Define custom variables to make your prompts more dynamic
          </p>
        </div>
      </div>

      <div className="space-y-6">
        <div className="rounded-lg border border-border/60 bg-background-secondary overflow-hidden">
          <div className="grid grid-cols-12 gap-4 p-4 bg-background-color font-medium text-secondary">
            <div className="col-span-3">Variable Name</div>
            <div className="col-span-2">Type</div>
            <div className="col-span-5">Value(s)</div>
            <div className="col-span-2">Actions</div>
          </div>

          <div className="divide-y divide-border/60">
            {variables.map((variable) => (
              <div key={variable.id} className="grid grid-cols-12 gap-4 p-4 items-start">
                <div className="col-span-3">
                  <Input
                    placeholder="Enter variable name"
                    value={variable.name}
                    onChange={(e) => updateVariableName(variable.id, e.target.value)}
                    className="bg-background-secondary/50 border-border focus:border-brand-400/50 focus:ring-brand-400/20"
                  />
                </div>

                <div className="col-span-2">
                  <Select
                    value={variable.type}
                    onValueChange={(value) =>
                      updateVariableType(variable.id, value as VariableType)
                    }
                  >
                    <SelectTrigger className="bg-background-secondary/50 border-border">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value={VariableType.Single}>Single</SelectItem>
                      <SelectItem value={VariableType.List}>List</SelectItem>
                      <SelectItem value={VariableType.Map}>Map</SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                <div className="col-span-5">
                  {variable.type !== VariableType.Single ? (
                    <Collapsible className="space-y-2" open={variable.isOpen}>
                      <div className="flex items-center justify-between">
                        <Label className="text-primary">Values ({variable.values.length})</Label>
                        <CollapsibleTrigger asChild>
                          <Button
                            variant="ghost"
                            size="sm"
                            className="hover:bg-hover p-1 w-8 h-8 text-secondary"
                            onClick={() => toggleCollapsible(variable.id)}
                          >
                            <ChevronDown
                              className={`h-4 w-4 transition-transform duration-200 ${
                                variable.isOpen ? 'rotate-180' : ''
                              }`}
                            />
                          </Button>
                        </CollapsibleTrigger>
                      </div>
                      <CollapsibleContent className="space-y-2">
                        {variable.values.map((item, index) => (
                          <div key={index} className="flex items-center gap-2">
                            <GripVertical className="h-4 w-4 text-secondary shrink-0" />
                            {variable.type === VariableType.Map && (
                              <Input
                                placeholder="Key"
                                value={item.key || ''}
                                onChange={(e) =>
                                  updateValue(variable.id, index, e.target.value, true)
                                }
                                className="bg-background-secondary/50 border-border focus:border-brand-400/50 focus:ring-brand-400/20"
                              />
                            )}
                            <Input
                              placeholder="Value"
                              value={item.value}
                              onChange={(e) => updateValue(variable.id, index, e.target.value)}
                              className="bg-background-secondary/50 border-border focus:border-brand-400/50 focus:ring-brand-400/20"
                            />
                            <Button
                              variant="ghost"
                              size="icon"
                              onClick={() => removeValue(variable.id, index)}
                              disabled={variable.values.length === 1}
                              className="text-secondary hover:text-primary hover:bg-hover"
                            >
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          </div>
                        ))}
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => addValue(variable.id)}
                          className="w-full border-border hover:bg-hover dark:hover:bg-neutral-700/50 text-primary dark:text-neutral-300"
                        >
                          <Plus className="h-4 w-4 mr-2" />
                          Add Value
                        </Button>
                      </CollapsibleContent>
                    </Collapsible>
                  ) : (
                    <Input
                      placeholder="Enter value"
                      value={variable.values[0]?.value || ''}
                      onChange={(e) => updateValue(variable.id, 0, e.target.value)}
                      className="bg-background-secondary/50 border-border focus:border-brand-400/50 focus:ring-brand-400/20"
                    />
                  )}
                </div>

                <div className="col-span-2 flex justify-end">
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => removeVariable(variable.id)}
                    className="text-secondary dark:text-neutral-400 hover:text-primary dark:hover:text-neutral-300 hover:bg-hover dark:hover:bg-neutral-700/50"
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </div>

        <Button
          variant="outline"
          onClick={addVariable}
          className="w-full border-border hover:bg-neutral-700/50 text-neutral-300"
        >
          <Plus className="h-4 w-4 mr-2" />
          Add Variable
        </Button>

        <div className="flex justify-end gap-4">
          <Button
            variant="outline"
            onClick={handleDiscard}
            disabled={!isDirty}
            className="border-border hover:bg-neutral-700/50 text-neutral-300"
          >
            Discard Changes
          </Button>
          <Button
            onClick={handleSave}
            disabled={!isDirty}
            className={cn(
              'bg-brand-500/20 text-brand-400 hover:bg-brand-500/30 border-brand-500/30',
              !isDirty && 'opacity-50',
            )}
          >
            Save Changes
          </Button>
        </div>
      </div>
    </div>
  );
};

export default DynamicVariables;
