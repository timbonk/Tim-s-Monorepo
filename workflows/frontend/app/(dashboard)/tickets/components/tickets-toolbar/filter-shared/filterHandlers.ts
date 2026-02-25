import type { TicketFilter } from '@/app/(dashboard)/dashboard/types';
import type { Filters, NumberRange } from '../../../types';
import { CustomFieldFilterMode } from '../../../types';
import { CustomFieldType } from '@/app/(dashboard)/custom_fields/types';

export const PRESENCE_DISPLAY = 'Has value';

export interface FilterHandler {
  getOptions(filters: Filters): string[];
  getSelected(filter: TicketFilter, filters: Filters): string[];
  toggle(filter: TicketFilter, displayValue: string, filters: Filters): Partial<TicketFilter>;
  selectAll(
    filter: TicketFilter,
    checked: boolean,
    options: string[],
    filters: Filters,
  ): Partial<TicketFilter>;
  clear(filter: TicketFilter): Partial<TicketFilter>;
}

function filterVal(filter: TicketFilter, key: string): unknown {
  return (filter as unknown as Record<string, unknown>)[key];
}

function cleanOptions(raw: string[]): string[] {
  return raw.filter((v) => v != null && v !== '' && v !== 'null' && v !== 'undefined');
}

function makeOrderSort(order: Record<string, number>) {
  return (a: string, b: string) => (order[a.toLowerCase()] ?? 99) - (order[b.toLowerCase()] ?? 99);
}

export const RESOLUTION_SORT = makeOrderSort({
  resolved: 0,
  transferred: 1,
  unresolved: 2,
  abandoned: 3,
  not_applicable: 4,
});

export const SENTIMENT_SORT = makeOrderSort({
  very_happy: 0,
  happy: 1,
  neutral: 2,
  unhappy: 3,
});

export function stringArrayHandler(args: {
  filterKey: string;
  optionsKey: keyof Filters;
  sort?: (a: string, b: string) => number;
}): FilterHandler {
  const { filterKey, optionsKey, sort } = args;
  return {
    getOptions(filters) {
      const opts = filters[optionsKey];
      const raw = Array.isArray(opts) ? opts.map(String) : [];
      const cleaned = cleanOptions(raw);
      return sort ? cleaned.sort(sort) : cleaned;
    },
    getSelected(filter) {
      const val = filterVal(filter, filterKey);
      if (!val || !Array.isArray(val)) return [];
      return val.map(String);
    },
    toggle(filter, value) {
      const current = (filterVal(filter, filterKey) as string[] | undefined) || [];
      const next = current.includes(value)
        ? current.filter((v) => v !== value)
        : [...current, value];
      return { [filterKey]: next.length > 0 ? next : undefined };
    },
    selectAll(_filter, checked, options) {
      return { [filterKey]: checked ? options : undefined };
    },
    clear() {
      return { [filterKey]: undefined };
    },
  };
}

export function mappedEnumHandler(args: {
  filterKey: string;
  displayToStored: Record<string, string>;
}): FilterHandler {
  const { filterKey, displayToStored } = args;
  const storedToDisplay = Object.fromEntries(
    Object.entries(displayToStored).map(([d, s]) => [s, d]),
  );
  const allDisplayValues = Object.keys(displayToStored);
  const allStoredValues = Object.values(displayToStored);

  return {
    getOptions() {
      return allDisplayValues;
    },
    getSelected(filter) {
      const val = filterVal(filter, filterKey);
      if (!val || !Array.isArray(val)) return [];
      return val.map((v: string) => storedToDisplay[v] || v);
    },
    toggle(filter, displayValue) {
      const storedVal = displayToStored[displayValue] || displayValue;
      const current = (filterVal(filter, filterKey) as string[] | undefined) || [];
      const next = current.includes(storedVal)
        ? current.filter((v) => v !== storedVal)
        : [...current, storedVal];
      return { [filterKey]: next.length > 0 ? next : undefined };
    },
    selectAll(_filter, checked) {
      return { [filterKey]: checked ? [...allStoredValues] : undefined };
    },
    clear() {
      return { [filterKey]: undefined };
    },
  };
}

export function booleanArrayHandler(args: {
  filterKey: string;
  trueLabel: string;
  falseLabel: string;
}): FilterHandler {
  const { filterKey, trueLabel, falseLabel } = args;
  return {
    getOptions() {
      return [falseLabel, trueLabel];
    },
    getSelected(filter) {
      const val = filterVal(filter, filterKey);
      if (!val || !Array.isArray(val)) return [];
      return val.map((b: boolean) => (b ? trueLabel : falseLabel));
    },
    toggle(filter, displayValue) {
      const boolVal = displayValue === trueLabel;
      const current = (filterVal(filter, filterKey) as boolean[] | undefined) || [];
      const next = current.includes(boolVal)
        ? current.filter((v) => v !== boolVal)
        : [...current, boolVal];
      return { [filterKey]: next.length > 0 ? next : undefined };
    },
    selectAll(_filter, checked) {
      return { [filterKey]: checked ? [true, false] : undefined };
    },
    clear() {
      return { [filterKey]: undefined };
    },
  };
}

export function singleBooleanHandler(args: {
  filterKey: string;
  trueLabel: string;
  falseLabel: string;
}): FilterHandler {
  const { filterKey, trueLabel, falseLabel } = args;
  return {
    getOptions() {
      return [trueLabel, falseLabel];
    },
    getSelected(filter) {
      const val = filterVal(filter, filterKey);
      if (val === undefined) return [];
      return [val ? trueLabel : falseLabel];
    },
    toggle(filter, displayValue) {
      const boolVal = displayValue === trueLabel;
      const current = filterVal(filter, filterKey) as boolean | undefined;
      return { [filterKey]: current === boolVal ? undefined : boolVal };
    },
    selectAll() {
      return { [filterKey]: undefined };
    },
    clear() {
      return { [filterKey]: undefined };
    },
  };
}

export function objectArrayHandler<T extends object>(args: {
  filterKey: string;
  optionsKey: keyof Filters;
  displayField: keyof T & string;
}): FilterHandler {
  const { filterKey, optionsKey, displayField } = args;
  return {
    getOptions(filters) {
      const opts = filters[optionsKey];
      if (!Array.isArray(opts)) return [];
      return cleanOptions(opts.map((o) => String((o as T)[displayField])));
    },
    getSelected(filter) {
      const val = filterVal(filter, filterKey);
      if (!val || !Array.isArray(val)) return [];
      return val.map((o: T) => String(o[displayField]));
    },
    toggle(filter, displayValue, filters) {
      const current = (filterVal(filter, filterKey) || []) as T[];
      const found = current.find((o) => String(o[displayField]) === displayValue);
      if (found) {
        const next = current.filter((o) => String(o[displayField]) !== displayValue);
        return { [filterKey]: next.length > 0 ? next : undefined };
      }
      const allObjects = (filters[optionsKey] || []) as T[];
      const obj = allObjects.find((o) => String(o[displayField]) === displayValue);
      if (!obj) return {};
      return { [filterKey]: [...current, obj] };
    },
    selectAll(_filter, checked, _options, filters) {
      return { [filterKey]: checked ? [...(filters[optionsKey] as T[])] : undefined };
    },
    clear() {
      return { [filterKey]: undefined };
    },
  };
}

export function idReferenceHandler<T extends object>(args: {
  filterKey: string;
  optionsKey: keyof Filters;
  idField: keyof T & string;
  nameField: keyof T & string;
}): FilterHandler {
  const { filterKey, optionsKey, idField, nameField } = args;
  return {
    getOptions(filters) {
      const opts = filters[optionsKey];
      if (!Array.isArray(opts)) return [];
      return cleanOptions(opts.map((o) => String((o as T)[nameField])));
    },
    getSelected(filter, filters) {
      const ids = filterVal(filter, filterKey);
      if (!ids || !Array.isArray(ids)) return [];
      const allObjs = (filters[optionsKey] || []) as T[];
      return ids
        .map((id: string) => {
          const obj = allObjs.find((o) => o[idField] === id);
          return obj ? String(obj[nameField]) : undefined;
        })
        .filter(Boolean) as string[];
    },
    toggle(filter, displayValue, filters) {
      const allObjs = (filters[optionsKey] || []) as T[];
      const obj = allObjs.find((o) => String(o[nameField]) === displayValue);
      if (!obj) return {};
      const id = obj[idField] as string;
      const current = (filterVal(filter, filterKey) as string[] | undefined) || [];
      const next = current.includes(id) ? current.filter((v) => v !== id) : [...current, id];
      return { [filterKey]: next.length > 0 ? next : undefined };
    },
    selectAll(_filter, checked, _options, filters) {
      const allIds = ((filters[optionsKey] || []) as T[]).map((o) => o[idField] as string);
      return { [filterKey]: checked ? allIds : undefined };
    },
    clear() {
      return { [filterKey]: undefined };
    },
  };
}

export function numberArrayHandler(args: {
  filterKey: string;
  optionsKey: keyof Filters;
  sort?: (a: string, b: string) => number;
}): FilterHandler {
  const { filterKey, optionsKey, sort } = args;
  return {
    getOptions(filters) {
      const opts = filters[optionsKey];
      if (!Array.isArray(opts)) return [];
      const cleaned = cleanOptions(opts.map(String));
      return sort ? cleaned.sort(sort) : cleaned;
    },
    getSelected(filter) {
      const val = filterVal(filter, filterKey);
      if (!val || !Array.isArray(val)) return [];
      return val.map(String);
    },
    toggle(filter, value) {
      const numVal = Number(value);
      if (Number.isNaN(numVal)) return {};
      const current = Array.from(
        new Set(
          ((filterVal(filter, filterKey) as number[]) || [])
            .map((v) => Number(v))
            .filter((v) => !Number.isNaN(v)),
        ),
      );
      const next = current.includes(numVal)
        ? current.filter((v) => v !== numVal)
        : [...current, numVal];
      return { [filterKey]: next.length > 0 ? next : undefined };
    },
    selectAll(_filter, checked, options) {
      const allNums = Array.from(
        new Set(options.map((v) => Number(v)).filter((v) => !Number.isNaN(v))),
      );
      return { [filterKey]: checked ? allNums : undefined };
    },
    clear() {
      return { [filterKey]: undefined };
    },
  };
}

function formatDuration(minutes: number): string {
  if (minutes === 0) return '0 min';
  if (minutes < 60) return `${minutes} min`;
  const hours = minutes / 60;
  if (Number.isInteger(hours)) return `${hours} hr`;
  return `${minutes} min`;
}

export function rangeHandler(): FilterHandler {
  return {
    getOptions() {
      return [];
    },
    getSelected(filter) {
      const dr = filter.duration_range;
      if (dr.min === 0 && dr.max === 0) return [];
      return [`${formatDuration(dr.min)} – ${formatDuration(dr.max)}`];
    },
    toggle() {
      return {};
    },
    selectAll() {
      return {};
    },
    clear() {
      return { duration_range: { min: 0, max: 0 } };
    },
  };
}

function updateCustomFields(
  filter: TicketFilter,
  cfId: string,
  updater: (
    current: (boolean | number | string | NumberRange)[],
  ) => (boolean | number | string | NumberRange)[] | null,
): Partial<TicketFilter> {
  const customFields = { ...(filter.custom_fields || {}) };
  const result = updater(customFields[cfId] || []);
  if (!result || result.length === 0) {
    delete customFields[cfId];
  } else {
    customFields[cfId] = result;
  }
  return { custom_fields: Object.keys(customFields).length > 0 ? customFields : undefined };
}

export function customFieldHandler(args: {
  cfId: string;
  fieldType?: CustomFieldType;
}): FilterHandler {
  const { cfId, fieldType } = args;
  return {
    getOptions(filters) {
      if (fieldType === CustomFieldType.BOOLEAN) return ['true', 'false'];
      const cf = filters.custom_fields?.find((f) => f.id === cfId);
      return cleanOptions(cf?.options || []);
    },
    getSelected(filter) {
      const cfValues = filter.custom_fields?.[cfId];
      if (!cfValues) return [];
      const hasPresence = cfValues.includes(CustomFieldFilterMode.PRESENCE);
      const rest = cfValues
        .filter((v) => v !== CustomFieldFilterMode.PRESENCE)
        .map((v) => {
          if (typeof v === 'object' && v !== null && ('gte' in v || 'lte' in v)) {
            const range = v as NumberRange;
            if (range.gte !== undefined && range.lte !== undefined) {
              if (range.gte === range.lte) return String(range.gte);
              return `${range.gte} and ${range.lte}`;
            }
            if (range.gte !== undefined) return `≥ ${range.gte}`;
            if (range.lte !== undefined) return `≤ ${range.lte}`;
          }
          return String(v);
        });
      if (hasPresence) rest.unshift(PRESENCE_DISPLAY);
      return rest;
    },
    toggle(filter, value) {
      return updateCustomFields(filter, cfId, (current) => {
        if (fieldType === CustomFieldType.BOOLEAN) {
          const boolVal = value === 'true';
          const normalized = current.map((v) =>
            typeof v === 'boolean' ? v : String(v).toLowerCase() === 'true',
          );
          const exists = normalized.includes(boolVal);
          return exists
            ? current.filter(
                (v) =>
                  (typeof v === 'boolean' ? v : String(v).toLowerCase() === 'true') !== boolVal,
              )
            : [...current, boolVal];
        }
        const idx = current.indexOf(value);
        if (idx >= 0) {
          const next = [...current];
          next.splice(idx, 1);
          return next;
        }
        return [...current, value];
      });
    },
    selectAll(filter, checked, options) {
      return updateCustomFields(filter, cfId, () => {
        if (!checked) return null;
        return fieldType === CustomFieldType.BOOLEAN ? [true, false] : options;
      });
    },
    clear(filter) {
      return updateCustomFields(filter, cfId, () => null);
    },
  };
}
