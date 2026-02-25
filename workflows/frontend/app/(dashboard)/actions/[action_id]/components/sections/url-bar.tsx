import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import FilterDropdown from '@/components/ui/FilterDropdown';
import { REQUEST_TYPES } from '@/lists/api/actionsTypesList';
import { Loader2 } from 'lucide-react';
import React from 'react';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';

interface UrlBarProps {
  method: string;
  url: string;
  onMethodChange: (method: string) => void;
  onUrlChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
  onTest: () => void;
  loading: boolean;
}

export const UrlBar: React.FC<UrlBarProps> = ({
  method,
  url,
  onMethodChange,
  onUrlChange,
  onTest,
  loading,
}) => {
  const isMember = useIsMemberRole();
  const [openDropdown, setOpenDropdown] = React.useState<string | null>(null);

  // Determine method color
  const getMethodColor = (method: string) => {
    switch (method.toUpperCase()) {
      case 'GET':
        return 'text-green-400';
      case 'POST':
      case 'PUT':
        return 'text-yellow-300';
      case 'DELETE':
        return 'text-red-400';
      default:
        return 'text-secondary';
    }
  };

  return (
    <div className="flex items-center w-full h-12 gap-2">
      <div className="flex items-center h-10 bg-background border border-border rounded-md overflow-hidden flex-1">
        <div className="flex items-center h-full">
          <FilterDropdown
            label="Method"
            options={REQUEST_TYPES}
            selectedOptions={[method || 'GET']}
            onOptionToggle={onMethodChange}
            allowMultiple={false}
            openDropdown={openDropdown}
            handleDropdownOpen={setOpenDropdown}
            handleDropdownClose={() => setOpenDropdown(null)}
            loading={false}
            showSearch={false}
            variant={'ghost'}
            triggerClassName={`h-10 min-w-[120px] px-3 bg-transparent font-semibold focus:outline-none ${getMethodColor(method)}`}
          />
        </div>
        <div className="h-6 border-r border-border mx-1" />
        <Input
          value={url}
          onChange={onUrlChange}
          placeholder="https://example.com"
          className="flex-1 h-10 bg-transparent text-primary placeholder:text-placeholder focus-visible:ring-0 focus-visible:ring-offset-0 rounded-none border-none shadow-none"
        />
      </div>
      <Button
        variant="default"
        size="sm"
        className="h-10 px-6 rounded-md"
        onClick={onTest}
        disabled={loading || isMember}
      >
        {loading ? (
          <div className="flex items-center gap-2">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>Loading...</span>
          </div>
        ) : (
          'Test'
        )}
      </Button>
    </div>
  );
};
