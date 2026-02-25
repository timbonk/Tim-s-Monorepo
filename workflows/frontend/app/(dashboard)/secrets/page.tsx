'use client';

import React, { useMemo, useState, useCallback } from 'react';
import { useRouter } from 'next/navigation';
import { formatDistanceToNow } from 'date-fns';
import { KeyRound, Plus, SearchX, Eye, EyeOff } from 'lucide-react';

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
import { Textarea } from '@/components/ui/textarea';
import { AuthRole } from '@/types/auth';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import useIsLeastRole from '@/hooks/auth/useIsLeastRole';
import { Button as UIButton } from '@/packages/ui/Button';
import { Table, type TableColumn } from '@/packages/ui/Table';
import { TicketCellContent } from '../tickets/components/tickets-table/components/ticket-cell';
import { ToolbarSearch } from '../tickets/components/tickets-toolbar/ToolbarSearch';
import DatabaseIcon from '@/app/components/icons/nucleo/outline/database';
import { PaginationWrapper } from '@/components/ui/pagination';

import { useSecrets, useCreateSecret } from './page.state';
import type { Secret } from './types';

// =============================================================================
// Create Secret Dialog
// =============================================================================

interface CreateSecretDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

function CreateSecretDialog({ open, onOpenChange }: CreateSecretDialogProps) {
  const [name, setName] = useState('');
  const [value, setValue] = useState('');
  const [description, setDescription] = useState('');
  const [showValue, setShowValue] = useState(false);
  const createMutation = useCreateSecret();

  const isValidName = /^[A-Za-z][A-Za-z0-9_-]{0,99}$/.test(name);
  const canSubmit = name.trim() && value.length > 0 && isValidName && !createMutation.isPending;

  const handleCreate = async () => {
    if (!canSubmit) return;
    try {
      await createMutation.mutateAsync({
        name: name.trim(),
        value,
        description: description.trim() || undefined,
      });
      onOpenChange(false);
      setName('');
      setValue('');
      setDescription('');
      setShowValue(false);
    } catch (e) {
      // keep dialog open on error
    }
  };

  const handleOpenChange = (open: boolean) => {
    onOpenChange(open);
    if (!open) {
      setName('');
      setValue('');
      setDescription('');
      setShowValue(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-[480px]">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <KeyRound className="h-5 w-5" />
            Create Secret
          </DialogTitle>
          <DialogDescription>
            Create a new secret for your team. The value will be stored securely and cannot be
            viewed after creation.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-4 py-2">
          <div className="space-y-2">
            <Label htmlFor="secret-name">Name</Label>
            <Input
              id="secret-name"
              placeholder="MY_API_KEY"
              value={name}
              onChange={(e) => setName(e.target.value)}
              autoFocus
            />
            <p className="text-xs text-muted-foreground">
              Must start with a letter. Only letters, numbers, underscores, and hyphens. Max 100
              characters.
            </p>
          </div>
          <div className="space-y-2">
            <Label htmlFor="secret-value">Value</Label>
            <div className="relative">
              <Input
                id="secret-value"
                type={showValue ? 'text' : 'password'}
                placeholder="Enter secret value"
                value={value}
                onChange={(e) => setValue(e.target.value)}
                className="pr-10"
              />
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="absolute right-0 top-0 h-full px-3 hover:bg-transparent"
                onClick={() => setShowValue(!showValue)}
              >
                {showValue ? (
                  <EyeOff className="h-4 w-4 text-muted-foreground" />
                ) : (
                  <Eye className="h-4 w-4 text-muted-foreground" />
                )}
              </Button>
            </div>
            <p className="text-xs text-muted-foreground">Cannot be viewed after save.</p>
          </div>
          <div className="space-y-2">
            <Label htmlFor="secret-description">Description (optional)</Label>
            <Textarea
              id="secret-description"
              placeholder="What is this secret used for?"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={2}
            />
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => handleOpenChange(false)}>
            Cancel
          </Button>
          <Button onClick={handleCreate} disabled={!canSubmit}>
            {createMutation.isPending ? 'Creating...' : 'Create Secret'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

// =============================================================================
// Main Page Component
// =============================================================================

type SecretTableRow = {
  id: string;
  name: string;
  status: string;
  value_hint: string;
  created_by_name: string;
  created_at: number;
};

const ROWS_PER_PAGE = 50;

function SecretsPage() {
  const router = useRouter();
  const { data: secrets, isPending } = useSecrets(true);
  const canManageSecrets = useIsLeastRole(AuthRole.ADMIN);

  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [currentPage, setCurrentPage] = useState(1);

  const handleSearchChange = useCallback((value: string) => {
    setSearchQuery(value);
    setCurrentPage(1);
  }, []);

  const filteredSecrets = useMemo<Secret[]>(() => {
    if (!secrets || secrets.length === 0) return [];
    const query = searchQuery.trim().toLowerCase();

    const sorted = [...secrets].sort((a, b) => {
      return (b.created_at || 0) - (a.created_at || 0);
    });

    if (!query) return sorted;
    return sorted.filter(
      (secret) =>
        secret.name.toLowerCase().includes(query) ||
        secret.description?.toLowerCase().includes(query),
    );
  }, [secrets, searchQuery]);

  const tableRows = useMemo<SecretTableRow[]>(() => {
    return filteredSecrets.map((s) => ({
      id: s.id,
      name: s.name,
      status: s.status,
      value_hint: s.value_hint,
      created_by_name: s.created_by_name,
      created_at: s.created_at,
    }));
  }, [filteredSecrets]);

  const totalPages = useMemo(
    () => Math.max(1, Math.ceil(tableRows.length / ROWS_PER_PAGE)),
    [tableRows.length],
  );

  const effectivePage = Math.min(currentPage, totalPages);

  const paginatedRows = useMemo(() => {
    const start = (effectivePage - 1) * ROWS_PER_PAGE;
    return tableRows.slice(start, start + ROWS_PER_PAGE);
  }, [effectivePage, tableRows]);

  const columns = useMemo<TableColumn<SecretTableRow>[]>(
    () => [
      {
        dataKey: 'name',
        title: 'Name',
        width: '28%',
        render: (value, row) => (
          <TicketCellContent value={value} cellKey="name" copyable isPrimaryColumn fullData={row} />
        ),
      },
      {
        dataKey: 'status',
        title: 'Status',
        width: '14%',
        render: (value) => {
          const status = String(value || '').toLowerCase();
          const dotColor = status === 'active' ? 'bg-green-500' : 'bg-gray-400';
          const label = status === 'active' ? 'Active' : 'Disabled';
          return (
            <span className="inline-flex items-center gap-2 text-xs leading-4 text-primary">
              <span className={`h-2 w-2 shrink-0 rounded-full ${dotColor}`} />
              {label}
            </span>
          );
        },
      },
      {
        dataKey: 'value_hint',
        title: 'Value Hint',
        width: '16%',
        render: (value) => (
          <span className="font-mono text-xs leading-4 text-secondary">{String(value || '—')}</span>
        ),
      },
      {
        dataKey: 'created_by_name',
        title: 'Created By',
        width: '18%',
        render: (value) => (
          <span className="truncate text-xs leading-4 text-secondary">{String(value || '—')}</span>
        ),
      },
      {
        dataKey: 'created_at',
        title: 'Created',
        width: '16%',
        render: (value) => {
          const createdDate = value != null ? new Date(value as number) : null;
          const display =
            createdDate && !isNaN(createdDate.getTime())
              ? formatDistanceToNow(createdDate, { addSuffix: true })
              : '—';
          return <span className="text-xs leading-4 text-secondary">{display}</span>;
        },
      },
    ],
    [],
  );

  const handleRowClick = useCallback(
    (row: SecretTableRow) => {
      router.push(`/secrets/${row.id}`);
    },
    [router],
  );

  return (
    <div className="h-full min-h-0">
      <div className="flex h-full min-h-0 flex-col overflow-hidden bg-background">
        <div className="flex h-12 w-full items-center gap-2 border-b border-b-black/[0.09] p-2">
          <div className="flex h-7 shrink-0 items-center gap-1.5 overflow-hidden rounded-lg py-1.5 pl-1 pr-1.5">
            <div className="flex size-5 items-center justify-center rounded-md">
              <DatabaseIcon className="size-3 text-[#202020]" width={12} height={12} />
            </div>
            <span className="whitespace-nowrap text-xs font-medium leading-4 text-[#202020]">
              Secrets
            </span>
          </div>
          <div className="min-w-0 flex-1">
            <ToolbarSearch
              value={searchQuery}
              onChange={handleSearchChange}
              placeholder="Search secrets"
            />
          </div>
          {canManageSecrets && (
            <div className="shrink-0">
              <UIButton
                className="h-7"
                size="sm"
                leftIcon={<Plus />}
                onClick={() => setIsCreateOpen(true)}
              >
                Create secret
              </UIButton>
            </div>
          )}
        </div>
        <div className="min-h-0 flex-1 px-2 pt-2">
          <Table<SecretTableRow>
            data={paginatedRows}
            rowKey="id"
            columns={columns}
            loading={isPending}
            onRowClick={handleRowClick}
            emptyContent={
              <div className="flex flex-col items-center justify-center gap-2 py-16">
                {searchQuery ? (
                  <SearchX className="h-8 w-8 text-muted-foreground" />
                ) : (
                  <KeyRound className="h-8 w-8 text-muted-foreground" />
                )}
                <p className="text-sm font-medium">
                  {searchQuery ? 'No secrets match your search' : 'No secrets yet'}
                </p>
                <p className="text-xs text-muted-foreground">
                  {searchQuery
                    ? 'Try a different query or clear filters.'
                    : 'Create a secret to securely store API keys, tokens, and other sensitive values.'}
                </p>
              </div>
            }
            pagination={
              <PaginationWrapper
                currentPage={effectivePage}
                totalPages={totalPages}
                rowsPerPage={ROWS_PER_PAGE}
                totalFiltered={tableRows.length}
                onPageChange={(page) => {
                  setCurrentPage(Math.min(Math.max(1, page), totalPages));
                }}
                onRowsPerPageChange={() => {}}
                entitySingular="secret"
                entityPlural="secrets"
              />
            }
          />
        </div>
      </div>
      <CreateSecretDialog open={isCreateOpen} onOpenChange={setIsCreateOpen} />
    </div>
  );
}

export default withProtectedRoute(SecretsPage, AuthRole.MEMBER);
