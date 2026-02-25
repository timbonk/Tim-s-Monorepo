'use client';

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  useAddCustomField,
  useGetRubricFields,
  useUpdateCustomField,
} from '@/app/(dashboard)/custom_fields/page.state';
import { CustomFieldsTable } from '@/app/(dashboard)/custom_fields/components/CustomFieldsTable';
import { Button } from '@/components/ui/button';
import { Plus } from 'lucide-react';
import CustomFieldDialog from '@/app/(dashboard)/custom_fields/components/dialogs/custom-field-dialog';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import type { CustomField } from '@/app/(dashboard)/custom_fields/types';

const QARubricsTab = () => {
  const { data: fields, isLoading } = useGetRubricFields();
  const isMember = useIsMemberRole();

  // Create rubric dialog state
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const addCustomField = useAddCustomField();
  const updateCustomField = useUpdateCustomField();

  // Edit rubric dialog state
  const [isEditOpen, setIsEditOpen] = useState(false);
  const [selectedCustomField, setSelectedCustomField] = useState<CustomField | null>(null);

  // Close dialog on successful creation
  useEffect(() => {
    if (isCreateOpen && addCustomField.isSuccess) {
      setIsCreateOpen(false);
    }
  }, [isCreateOpen, addCustomField.isSuccess]);

  const onRowClick = (cf: CustomField) => {
    if (!cf) return;
    setSelectedCustomField(cf);
    setIsEditOpen(true);
  };

  const headerSection = useMemo(
    () => (
      <div className="pt-2">
        <div className="flex justify-between items-center">
          <div>
            <h2 className="text-sm font-medium text-foreground tracking-tight">Rubrics</h2>
            <p className="text-xs text-gray-400 mt-1">Add custom rubrics to evaluate your agents</p>
          </div>
          <Button
            onClick={() => setIsCreateOpen(true)}
            size="sm"
            disabled={isMember}
            variant="outline"
            className="bg-muted/50 hover:bg-background-secondary hover:text-brand border-border shadow-sm transition-all duration-200"
          >
            <Plus className="mr-2 h-4 w-4" />
            Create rubric field
          </Button>
        </div>
      </div>
    ),
    [isMember],
  );

  const handleCreateSubmit = useCallback(
    (field: CustomField) => {
      // Ensure created field is marked for Rubrics
      addCustomField.mutate({ ...field, used_in_rubrics: true } as CustomField);
    },
    [addCustomField],
  );

  return (
    <div className="h-full flex flex-col">
      <CustomFieldsTable
        fields={fields || []}
        isLoading={isLoading}
        readOnly
        headerSection={headerSection}
        onRowClick={(cf) => onRowClick(cf)}
      />

      <CustomFieldDialog
        isOpen={isCreateOpen}
        onClose={() => setIsCreateOpen(false)}
        onSuccess={() => setIsCreateOpen(false)}
        initialCustomField={undefined}
        onSubmit={handleCreateSubmit}
        showModelConfig={true}
      />

      <CustomFieldDialog
        isOpen={isEditOpen}
        onClose={() => {
          setIsEditOpen(false);
          setSelectedCustomField(null);
        }}
        onSuccess={() => {
          setIsEditOpen(false);
          setSelectedCustomField(null);
        }}
        initialCustomField={selectedCustomField || undefined}
        onSubmit={updateCustomField.mutate}
        showModelConfig={true}
      />
    </div>
  );
};

export default QARubricsTab;
