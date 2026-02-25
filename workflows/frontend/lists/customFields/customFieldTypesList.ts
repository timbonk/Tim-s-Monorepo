import { CustomFieldType } from '@/app/(dashboard)/custom_fields/types';

export const customFieldTypesList: Array<{ value: CustomFieldType; label: string }> = [
  { value: CustomFieldType.STRING, label: 'String' },
  { value: CustomFieldType.NUMBER, label: 'Number' },
  { value: CustomFieldType.BOOLEAN, label: 'Boolean' },
  { value: CustomFieldType.SELECTOR, label: 'Selector' },
  { value: CustomFieldType.OBJECT, label: 'Object' },
];
