'use client';

import * as React from 'react';
import { useState } from 'react';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Plus, XIcon } from 'lucide-react';

interface CreatableMultiSelectProps {
  value: string[];
  onChange: (newValue: string[]) => void;
  label: string;
  maxOptions: number;
}

export const CreatableMultiSelect: React.FC<CreatableMultiSelectProps> = ({
  value,
  onChange,
  label,
  maxOptions,
}) => {
  const [inputValue, setInputValue] = useState('');

  const handleAddOption = () => {
    const trimmedValue = inputValue.trim();
    if (trimmedValue && !value.includes(trimmedValue) && value.length < maxOptions) {
      onChange([...value, trimmedValue]);
      setInputValue('');
    }
  };

  const handleRemoveOption = (optionToRemove: string) => {
    onChange(value.filter((option) => option !== optionToRemove));
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      handleAddOption();
    }
  };

  const isMaxOptionsReached = value.length >= maxOptions;

  return (
    <div className="space-y-2">
      <div className="flex space-x-2">
        <Input
          type="text"
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={`Press 'enter' or 'add ${label}' to save`}
        />
        <Button
          type="button"
          onClick={handleAddOption}
          className="gap-1"
          disabled={isMaxOptionsReached || inputValue.trim().length < 3}
        >
          <Plus />
          Add {label}
        </Button>
      </div>
      <div className="flex flex-wrap gap-2">
        {value.map((option) => (
          <Badge key={option} variant="secondary" className="flex items-center gap-1">
            {option}
            <button
              type="button"
              onClick={() => handleRemoveOption(option)}
              className="rounded-full p-0.5"
              aria-label={`Remove ${option}`}
            >
              <XIcon className="h-3 w-3" />
            </button>
          </Badge>
        ))}
      </div>
    </div>
  );
};
