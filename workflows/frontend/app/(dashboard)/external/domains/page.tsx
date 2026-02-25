'use client';

import React, { useMemo, useState } from 'react';
import PageContainer from '@/components/containers/PageContainer';
import PageHeader from '@/components/typography/PageHeader';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { AuthRole } from '@/types/auth';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import { useCreateDomain, useDomains } from './page.state';
import type { Domain } from '@/app/(dashboard)/external/domains/types';
import { formatDistanceToNow } from 'date-fns';
import { DomainStatusBadge } from '@/app/components/badges/domain-status-badge';
import { DynamicTable } from '@/components/tables/DynamicTable';
import { SearchBar } from '@/app/(dashboard)/tickets/components/SearchBar';
import { TableCell } from '@/components/ui/table';
import { SearchX } from 'lucide-react';
import { useRouter } from 'next/navigation';

type DomainRow = Domain & {
  scope: string;
};

type DomainCellProps = {
  value: any;
  cellKey: string;
  rowIndex: number;
  columnIndex: number;
  style?: React.CSSProperties;
  isPrimaryColumn?: boolean;
  fullData?: DomainRow;
};

const DomainCell: React.FC<DomainCellProps> = ({
  value,
  cellKey,
  rowIndex: _rowIndex,
  columnIndex,
  style,
  isPrimaryColumn,
  fullData,
}) => {
  const baseClasses = 'text-left pl-4 text-sm';
  const textClasses = isPrimaryColumn ? 'text-primary font-medium' : 'text-secondary';

  if (cellKey === 'status') {
    const statusValue = (fullData?.status ?? value) as Domain['status'];
    return (
      <TableCell className={baseClasses} style={style}>
        <div className="flex items-center">
          <DomainStatusBadge status={statusValue} />
        </div>
      </TableCell>
    );
  }

  if (cellKey === 'created_at') {
    const createdDate = fullData?.created_at
      ? new Date(fullData.created_at)
      : value
        ? new Date(value)
        : null;
    const display =
      createdDate && !isNaN(createdDate.getTime())
        ? formatDistanceToNow(createdDate, { addSuffix: true })
        : '—';

    return (
      <TableCell className={`${baseClasses} text-xs`} style={style}>
        <div className="flex items-center">
          <span className="text-muted-foreground">{display}</span>
        </div>
      </TableCell>
    );
  }

  if (cellKey === 'region') {
    const regionDisplay = value || 'us-east-1';
    return (
      <TableCell className={`${baseClasses} text-xs`} style={style}>
        <div className="flex items-center">
          <span className="text-muted-foreground">{regionDisplay}</span>
        </div>
      </TableCell>
    );
  }

  return (
    <TableCell className={baseClasses} style={style}>
      <div className="truncate">
        <span className={`${textClasses} truncate`}>{value ?? '—'}</span>
      </div>
    </TableCell>
  );
};

const DomainsPage = () => {
  const router = useRouter();
  const { data: domains, isLoading, isFetching } = useDomains(false);
  const createMutation = useCreateDomain(false);

  const [newDomainName, setNewDomainName] = useState('');
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');

  const filteredDomains = useMemo<Domain[]>(() => {
    if (!domains || domains.length === 0) return [];
    const query = searchQuery.trim().toLowerCase();

    const sorted = [...domains].sort((a, b) => {
      const aTime = a.created_at ? new Date(a.created_at).getTime() : 0;
      const bTime = b.created_at ? new Date(b.created_at).getTime() : 0;
      return bTime - aTime;
    });

    if (!query) return sorted;
    return sorted.filter((domain) => domain.name.toLowerCase().includes(query));
  }, [domains, searchQuery]);

  const tableData = useMemo<DomainRow[]>(() => {
    if (!filteredDomains.length) return [];
    return filteredDomains.map((domain) => ({
      ...domain,
      scope: domain.team_id ? 'Team' : 'Org-wide',
    }));
  }, [filteredDomains]);

  const columns = useMemo(
    () => [
      { key: 'name', header: 'Domain', width: '28%' },
      { key: 'status', header: 'Status', width: '16%' },
      { key: 'region', header: 'Region', width: '16%' },
      { key: 'scope', header: 'Scope', width: '16%' },
      { key: 'created_at', header: 'Created', width: '16%' },
    ],
    [],
  );

  const emptyState = useMemo(
    () => ({
      header: searchQuery ? 'No domains match your search' : 'No domains yet',
      description: searchQuery
        ? 'Try a different query or clear filters.'
        : 'Add a domain to fetch DNS records for verification.',
      icon: SearchX,
    }),
    [searchQuery],
  );

  const handleCreate = async () => {
    if (!newDomainName.trim()) return;
    try {
      await createMutation.mutateAsync({ name: newDomainName.trim() });
      setIsCreateOpen(false);
      setNewDomainName('');
    } catch (e) {
      // keep dialog open on error
    }
  };

  const handleRowClick = (domain: Domain) => {
    router.push(`/external/domains/${domain.id}`);
  };

  const headerSection = (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <PageHeader
          title="Email Domains"
          subtitle="Add and verify sending domains for Resend. Scope to org-wide or your current team."
        />
        <Dialog
          open={isCreateOpen}
          onOpenChange={(open) => {
            setIsCreateOpen(open);
            if (!open) setNewDomainName('');
          }}
        >
          <DialogTrigger asChild>
            <Button variant="default">Add Domain</Button>
          </DialogTrigger>
          <DialogContent className="sm:max-w-[480px]">
            <DialogHeader>
              <DialogTitle>Add a sending domain</DialogTitle>
              <DialogDescription>
                Enter the root domain you want to send from (e.g., example.com). Region is hidden
                and defaults to us-east-1.
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-4 py-2">
              <div className="space-y-2">
                <Label htmlFor="domain-name">Domain name</Label>
                <Input
                  id="domain-name"
                  placeholder="example.com"
                  value={newDomainName}
                  onChange={(e) => setNewDomainName(e.target.value)}
                  autoFocus
                />
              </div>
            </div>
            <DialogFooter>
              <Button
                onClick={handleCreate}
                disabled={createMutation.isPending || !newDomainName.trim()}
              >
                {createMutation.isPending ? 'Creating...' : 'Create domain'}
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>

      <div className="w-full md:w-80">
        <SearchBar
          value={searchQuery}
          onChange={setSearchQuery}
          onSearch={() => {}}
          placeholder="Search domains"
        />
      </div>
    </div>
  );

  return (
    <PageContainer>
      <div className="flex flex-col h-[calc(100vh-32px)]">
        <DynamicTable
          data={tableData}
          fullData={tableData}
          columns={columns}
          CellComponent={DomainCell}
          primaryColumns={['name']}
          isLoading={isLoading}
          isFetching={isFetching}
          onRowClick={(row) => handleRowClick(row)}
          headerSection={headerSection}
          pagination={null}
          emptyState={emptyState}
          tableContainerClassName="rounded-xl border border-muted-foreground/10 bg-background flex-1 overflow-hidden"
          containerClassName="space-y-4 w-full flex flex-col h-full max-w-full"
        />
        {isFetching && !isLoading && (
          <p className="mt-2 text-xs text-muted-foreground">Refreshing…</p>
        )}
      </div>
    </PageContainer>
  );
};

export default withProtectedRoute(DomainsPage, AuthRole.ADMIN);
