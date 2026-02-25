'use client';

import React from 'react';
import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { TableCell } from '@/components/ui/table';
import {
  MoreHorizontal,
  Edit,
  Trash2,
  Archive,
  ArchiveRestore,
  Globe,
  Users,
  FileText,
  Play,
} from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { CustomField, isCustomFieldArchived } from '../types';
import { ScopeIndicators } from './ScopeIndicators';

interface CustomFieldCellProps {
  value: any;
  cellKey: string;
  rowIndex: number;
  columnIndex: number;
  width?: string;
  style?: React.CSSProperties;
  copyable?: boolean;
  isPrimaryColumn?: boolean;
  isExternalLink?: boolean;
  isInternalLink?: boolean;
  fullData?: any;
  isSecondary?: boolean;
  isAdditionalRow?: boolean;
  additionalRowType?: string;
  isLastAdditionalRow?: boolean;
}

export const CustomFieldCell = ({
  value,
  cellKey,
  columnIndex,
  style,
  fullData,
}: CustomFieldCellProps) => {
  const customField: CustomField | undefined = fullData?.originalData || value?.originalData;
  const isArchived = customField ? isCustomFieldArchived(customField) : false;

  const baseClasses = 'text-left pl-4 text-xs';

  // If value is a React element (e.g., pre-rendered scopes), render directly
  if (React.isValidElement(value)) {
    return (
      <TableCell className={baseClasses} style={style}>
        {value}
      </TableCell>
    );
  }

  // Scopes column (if value is an array of attachments)
  if (cellKey === 'scopes') {
    return (
      <TableCell className={baseClasses} style={style}>
        <div className="flex">
          {Array.isArray(value) ? (
            <ScopeIndicators attachments={value} />
          ) : (
            <span className="text-secondary">—</span>
          )}
        </div>
      </TableCell>
    );
  }

  // Field type column (render as plain text)
  if (cellKey === 'field_type') {
    const text = typeof value === 'string' ? value : '—';
    return (
      <TableCell className={baseClasses} style={style}>
        <div className="truncate">
          <span className={`truncate ${isArchived ? 'text-muted-foreground' : 'text-secondary'}`}>
            {text}
          </span>
        </div>
      </TableCell>
    );
  }

  // Actions column
  if (cellKey === 'actions' && value && typeof value === 'object') {
    return (
      <TableCell className={`${baseClasses} text-right pr-4`} style={style}>
        <div className="flex justify-end">
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button
                variant="ghost"
                size="icon"
                className="p-0"
                onClick={(e) => e.stopPropagation()}
                disabled={value.disabled}
              >
                <MoreHorizontal className="scale-150" />
                <span className="sr-only">Open menu</span>
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              {value.onEdit && (
                <DropdownMenuItem onClick={value.onEdit}>
                  <Edit className="mr-2 h-4 w-4" />
                  {value.editText || 'Edit'}
                </DropdownMenuItem>
              )}
              {value.onBackfill && !isArchived && (
                <DropdownMenuItem onClick={value.onBackfill}>
                  <Play className="mr-2 h-4 w-4" />
                  {value.backfillText || 'Backfill'}
                </DropdownMenuItem>
              )}
              {value.onArchive && !isArchived && (
                <DropdownMenuItem onClick={value.onArchive}>
                  <Archive className="mr-2 h-4 w-4" />
                  {value.archiveText || 'Archive'}
                </DropdownMenuItem>
              )}
              {value.onUnarchive && (
                <DropdownMenuItem onClick={value.onUnarchive}>
                  <ArchiveRestore className="mr-2 h-4 w-4" />
                  {value.unarchiveText || 'Unarchive'}
                </DropdownMenuItem>
              )}
              {value.onDelete && (
                <DropdownMenuItem className="text-red-600" onClick={value.onDelete}>
                  <Trash2 className="mr-2 h-4 w-4" />
                  {value.deleteText || 'Delete'}
                </DropdownMenuItem>
              )}
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </TableCell>
    );
  }

  // Default text columns (name, description, etc.)
  const textValue =
    value === null || value === undefined ? '—' : typeof value === 'string' ? value : String(value);

  return (
    <TableCell className={baseClasses} style={style}>
      <div className="truncate">
        <span className={`truncate ${isArchived ? 'text-muted-foreground' : 'text-secondary'}`}>
          {textValue}
        </span>
      </div>
    </TableCell>
  );
};
