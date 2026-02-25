'use client';

import React, { useMemo } from 'react';
import { DynamicTable } from '@/components/tables/DynamicTable';
import { stringToSentenceCase } from '@/lib/strings/stringToSentenceCase';
import { CustomField, isCustomFieldArchived } from '../types';
import { customFieldTypesList } from '@/lists/customFields/customFieldTypesList';
import { CustomFieldCell } from './CustomFieldCell';

type ActionsConfig = {
  onEdit?: (cf: CustomField) => void;
  onArchive?: (cf: CustomField) => void;
  onUnarchive?: (cf: CustomField) => void;
  onDelete?: (cf: CustomField) => void;
  onBackfill?: (cf: CustomField) => void;
  isDisabled?: (cf: CustomField) => boolean;
};

interface CustomFieldsTableProps {
  fields: CustomField[];
  isLoading?: boolean;
  readOnly?: boolean;
  headerSection?: React.ReactNode;
  onRowClick?: (cf: CustomField) => void;
  actions?: ActionsConfig;
  copyableColumns?: string[];
  primaryColumns?: string[];
}

export const CustomFieldsTable = ({
  fields,
  isLoading = false,
  readOnly = false,
  headerSection,
  onRowClick,
  actions,
  copyableColumns = ['name', 'description', 'field_type'],
  primaryColumns = ['name', 'description', 'field_type'],
}: CustomFieldsTableProps) => {
  const rows = useMemo(() => {
    return (fields || []).map((cf) => {
      const typeLabel =
        customFieldTypesList.find((t) => t.value === cf.field_type)?.label ||
        stringToSentenceCase((cf.field_type as unknown as string) || '');

      const base: any = {
        name: cf.name || '',
        field_type: typeLabel,
        scopes: cf.attachments || [],
        description: cf.description || '',
        originalData: cf,
      };

      if (!readOnly && actions) {
        const disabled = actions.isDisabled?.(cf) ?? false;
        const isArchived = isCustomFieldArchived(cf);
        base.actions = {
          onEdit: actions.onEdit
            ? (e: React.MouseEvent) => {
                e.stopPropagation();
                actions.onEdit?.(cf);
              }
            : undefined,
          onArchive:
            !isArchived && actions.onArchive
              ? (e: React.MouseEvent) => {
                  e.stopPropagation();
                  actions.onArchive?.(cf);
                }
              : undefined,
          onUnarchive:
            isArchived && actions.onUnarchive
              ? (e: React.MouseEvent) => {
                  e.stopPropagation();
                  actions.onUnarchive?.(cf);
                }
              : undefined,
          // Only include delete for archived fields to match prior behavior
          onDelete:
            isArchived && actions.onDelete
              ? (e: React.MouseEvent) => {
                  e.stopPropagation();
                  actions.onDelete?.(cf);
                }
              : undefined,
          onBackfill: actions.onBackfill
            ? (e: React.MouseEvent) => {
                e.stopPropagation();
                actions.onBackfill?.(cf);
              }
            : undefined,
          editText: 'Edit',
          deleteText: 'Delete',
          archiveText: 'Archive',
          unarchiveText: 'Unarchive',
          backfillText: 'Backfill',
          disabled,
        };
      }

      return base;
    });
  }, [fields, readOnly, actions]);

  const columns = useMemo(() => {
    if (!rows.length) return [];
    const keys = Object.keys(rows[0]);
    return keys
      .filter((k) => k !== 'originalData')
      .map((key) => ({
        key,
        header: stringToSentenceCase(key),
        ...(key === 'actions' ? { isHidden: true, width: '80px' } : {}),
      }));
  }, [rows]);

  return (
    <DynamicTable
      data={rows}
      columns={columns}
      CellComponent={CustomFieldCell}
      copyableColumns={copyableColumns}
      primaryColumns={primaryColumns}
      isLoading={isLoading}
      isFetching={false}
      onRowClick={(row: any) => {
        const cf: CustomField | undefined = row?.originalData || row;
        if (!cf) return;
        onRowClick?.(cf);
      }}
      headerSection={headerSection}
      tableContainerClassName="rounded-md overflow-hidden"
      pagination={null}
      headerMapping={{ scopes: 'Active Scopes' }}
      emptyState={{
        header: 'No custom fields',
        description: 'Create your first custom field to get started.',
      }}
    />
  );
};
