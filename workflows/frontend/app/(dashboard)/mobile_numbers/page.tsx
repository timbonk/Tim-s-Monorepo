'use client';

import { useState, useCallback, useEffect, useMemo } from 'react';
import { Button as UIButton } from '@/packages/ui/Button';
import CreateNumberDialog from './components/dialogs/create-number-dialog';
import CreateWhatsAppSenderDialog from './components/dialogs/create-whatsapp-sender-dialog';
import { useMobileNumbers, useLiveAgents } from './page.state';
import { Plus, SearchX } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { TicketCellContent } from '../tickets/components/tickets-table/components/ticket-cell';
import { ToolbarSearch } from '../tickets/components/tickets-toolbar/ToolbarSearch';
import { APP_ROUTES } from '@/app/routes';
import DeleteNumberDialog from './components/dialogs/delete-number-dialog';
import EditAgentDialog from './components/dialogs/edit-agent-dialog';
import ViewDefaultsDialog from './components/dialogs/view-defaults-dialog';
import { MobileNumber, Providers } from './types';
import AnimatedEmptyState from '@/components/cards/emptyCards/animatedEmptyCards';
import PhoneNumberEmptyDisplayCards from '@/components/cards/emptyCards/animatedEmptyCards/phoneNumberEmptyDisplayCards';
import { useConfigs } from '../dashboard/page.state';
import { AuthRole } from '@/types/auth';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import { AgentDetailFiles, AgentDetailFolders, AgentType } from '../agents/types';
import useIsMemberRole from '@/hooks/auth/useIsMemberRole';
import { useSetSidebarBackState } from '@/jotai/navigation';
import { Table, type TableColumn } from '@/packages/ui/Table';
import PhoneIcon from '@/app/components/icons/nucleo/outline/phone';
import { PaginationWrapper } from '@/components/ui/pagination';
import { truncateString } from '@/lib/strings/truncateString';

type MobileNumberTableRow = {
  id: string;
  phone_number: {
    value: string;
    whatsapp_sender_sid?: string;
    whatsapp_sender_status?: string;
  };
  agent_name: string;
  agent_id: string;
  description: string;
  version: string;
  provider: string;
  defaults: string;
  actions?: string;
};

const ROWS_PER_PAGE = 50;

const MobileNumbersPage: React.FC = () => {
  const router = useRouter();
  const setSidebarBackState = useSetSidebarBackState();
  const isMember = useIsMemberRole();

  const [isAddingNumber, setIsAddingNumber] = useState(false);
  const [isAddingWhatsAppSender, setIsAddingWhatsAppSender] = useState(false);
  const { data: mobileNumbers, isLoading: isLoadingNumbers } = useMobileNumbers();
  const { data: liveAgents, isLoading: isLoadingAgents } = useLiveAgents();
  const {
    data: orgConfigs,
    isLoading: isLoadingOrgConfigs,
    isFetching: isFetchingOrgConfigs,
  } = useConfigs();
  const [searchQuery, setSearchQuery] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [selectedNumber, setSelectedNumber] = useState<MobileNumber | null>(null);
  const [selectedNumberForWhatsApp, setSelectedNumberForWhatsApp] = useState<MobileNumber | null>(
    null,
  );
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false);
  const [isEditDialogOpen, setIsEditDialogOpen] = useState(false);
  const [isViewDefaultsOpen, setIsViewDefaultsOpen] = useState(false);

  const voiceAgents = useMemo(
    () =>
      liveAgents?.filter(
        (a) => a.agent_type === AgentType.VOICE || a.agent_type === AgentType.MULTI_MODAL,
      ) || [],
    [liveAgents],
  );
  const allAgents = liveAgents || [];

  const isLoading = isLoadingNumbers || isLoadingAgents;

  const usedAgentIds =
    mobileNumbers?.map((number) => number.agent_id).filter((id): id is string => !!id) || [];

  useEffect(() => {
    if (orgConfigs && !isFetchingOrgConfigs && !isLoadingOrgConfigs) {
      const hasVoiceMedium = orgConfigs?.ticket_mediums?.includes('voice');
      if (!hasVoiceMedium) {
        router.push('/dashboard');
      }
    }
  }, [orgConfigs, isLoadingOrgConfigs, isFetchingOrgConfigs]);

  const handleAddClick = useCallback(() => {
    setIsAddingNumber(true);
  }, []);

  const handleCloseDialog = useCallback(() => {
    setIsAddingNumber(false);
  }, []);

  function handleSuccess() {
    setIsAddingNumber(false);
  }

  const handleSearchChange = useCallback((value: string) => {
    setSearchQuery(value);
    setCurrentPage(1);
  }, []);

  const filteredNumbers = useMemo(() => {
    if (!mobileNumbers || !Array.isArray(mobileNumbers)) return [];
    if (!searchQuery) return mobileNumbers;

    return mobileNumbers.filter(
      (number) =>
        number.number?.toLowerCase().includes(searchQuery.toLowerCase()) ||
        number.agent_name?.toLowerCase().includes(searchQuery.toLowerCase()) ||
        number.agent_id?.toLowerCase().includes(searchQuery.toLowerCase()) ||
        number.description?.toLowerCase().includes(searchQuery.toLowerCase()),
    );
  }, [mobileNumbers, searchQuery]);

  const getNumberKey = useCallback(
    (num: MobileNumber, index: number) => num.id || num.number || `__row_${index}`,
    [],
  );

  const numberByKey = useMemo(() => {
    return filteredNumbers.reduce(
      (acc, num, index) => {
        acc[getNumberKey(num, index)] = num;
        return acc;
      },
      {} as Record<string, MobileNumber>,
    );
  }, [filteredNumbers, getNumberKey]);

  const handleAgentClick = useCallback(
    (agentId: string) => {
      setSidebarBackState();
      router.push(
        APP_ROUTES.AGENTS.DETAIL.TAB(
          AgentDetailFolders.POLICIES + '_' + AgentDetailFiles.RULES,
          agentId,
        ),
      );
    },
    [setSidebarBackState, router],
  );

  const handleRowClick = useCallback(
    (row: MobileNumberTableRow) => {
      const number = numberByKey[row.id];
      if (number?.agent_id) {
        handleAgentClick(number.agent_id);
      }
    },
    [numberByKey, handleAgentClick],
  );

  const handleEdit = useCallback(
    (id: string, e: React.MouseEvent) => {
      e.stopPropagation();
      const number = numberByKey[id];
      if (number) {
        setSelectedNumber(number);
        setIsEditDialogOpen(true);
      }
    },
    [numberByKey],
  );

  const handleViewDefaults = useCallback(
    (id: string, e: React.MouseEvent) => {
      e.stopPropagation();
      const number = numberByKey[id];
      if (number) {
        setSelectedNumber(number);
        setIsViewDefaultsOpen(true);
      }
    },
    [numberByKey],
  );

  const handleDelete = useCallback(
    (id: string, e: React.MouseEvent) => {
      e.stopPropagation();
      const number = numberByKey[id];
      if (number) {
        setSelectedNumber(number);
        setIsDeleteDialogOpen(true);
      }
    },
    [numberByKey],
  );

  const handleRegisterWhatsApp = useCallback(
    (id: string, e: React.MouseEvent) => {
      e.stopPropagation();
      const number = numberByKey[id];
      if (number) {
        setSelectedNumberForWhatsApp(number);
        setIsAddingWhatsAppSender(true);
      }
    },
    [numberByKey],
  );

  const tableRows = useMemo<MobileNumberTableRow[]>(() => {
    return filteredNumbers.map((number, index) => {
      const defaultsCount = Object.keys(number.default_initialization_values || {}).length;
      const key = getNumberKey(number, index);
      return {
        id: key,
        phone_number: {
          value: number.number,
          whatsapp_sender_sid: number.whatsapp_sender_sid,
          whatsapp_sender_status: number.whatsapp_sender_status,
        },
        agent_name: number.agent_name || 'Unassigned',
        agent_id: number.agent_id
          ? truncateString({ str: number.agent_id, length: 10 })
          : 'Unassigned',
        description: number.description || '',
        version: number.agent_version != null ? `v${number.agent_version}` : 'Draft',
        provider: number.provider === Providers.TELNYX ? 'Telnyx' : 'Twilio',
        defaults: defaultsCount > 0 ? `${defaultsCount} keys` : '—',
        ...(isMember ? {} : { actions: key }),
      };
    });
  }, [filteredNumbers, isMember, getNumberKey]);

  const totalPages = useMemo(
    () => Math.max(1, Math.ceil(tableRows.length / ROWS_PER_PAGE)),
    [tableRows.length],
  );

  const effectivePage = Math.min(currentPage, totalPages);

  const paginatedRows = useMemo(() => {
    const start = (effectivePage - 1) * ROWS_PER_PAGE;
    return tableRows.slice(start, start + ROWS_PER_PAGE);
  }, [effectivePage, tableRows]);

  const columns = useMemo<TableColumn<MobileNumberTableRow>[]>(() => {
    const base: TableColumn<MobileNumberTableRow>[] = [
      {
        dataKey: 'phone_number',
        title: 'Phone Number',
        width: '180px',
        render: (value) => (
          <TicketCellContent value={value} cellKey="phone_number" copyable isPrimaryColumn />
        ),
      },
      {
        dataKey: 'agent_name',
        title: 'Agent Name',
        width: '200px',
        render: (value, row) => (
          <TicketCellContent
            value={value}
            cellKey="agent_name"
            copyable
            isPrimaryColumn
            fullData={row}
          />
        ),
      },
      {
        dataKey: 'agent_id',
        title: 'Agent ID',
        width: '120px',
        render: (value, row) => (
          <TicketCellContent value={value} cellKey="agent_id" copyable fullData={row} />
        ),
      },
      {
        dataKey: 'description',
        title: 'Description',
        width: '200px',
        render: (value, row) => (
          <TicketCellContent value={value} cellKey="description" copyable fullData={row} />
        ),
      },
      {
        dataKey: 'version',
        title: 'Version',
        width: '60px',
        render: (value) => (
          <span className="block max-w-full truncate text-xs leading-4 text-secondary">
            {String(value || '-')}
          </span>
        ),
      },
      {
        dataKey: 'provider',
        title: 'Provider',
        width: '100px',
        render: (value) => (
          <span className="block max-w-full truncate text-xs leading-4 text-secondary">
            {String(value || '-')}
          </span>
        ),
      },
      {
        dataKey: 'defaults',
        title: 'Default Init. Values',
        width: '140px',
        render: (value) => (
          <span className="block max-w-full truncate text-xs leading-4 text-secondary">
            {String(value || '—')}
          </span>
        ),
      },
    ];

    if (!isMember) {
      base.push({
        dataKey: 'actions',
        title: '',
        width: '80px',
        render: (_value, row) => {
          const number = numberByKey[row.id];
          const showRegisterWhatsApp =
            number?.provider === Providers.TWILIO && !number?.whatsapp_sender_sid;

          return (
            <TicketCellContent
              value={{
                onEdit: (e: React.MouseEvent) => handleEdit(row.id, e),
                onView: (e: React.MouseEvent) => handleViewDefaults(row.id, e),
                onDelete: (e: React.MouseEvent) => handleDelete(row.id, e),
                ...(showRegisterWhatsApp && {
                  onRegisterWhatsApp: (e: React.MouseEvent) => handleRegisterWhatsApp(row.id, e),
                  registerWhatsAppText: 'Register as WhatsApp Sender',
                }),
                editText: 'Edit agent',
                viewText: 'View default init. values',
                deleteText: 'Delete',
              }}
              cellKey="actions"
              fullData={row}
            />
          );
        },
      });
    }

    return base;
  }, [isMember, numberByKey, handleEdit, handleViewDefaults, handleDelete, handleRegisterWhatsApp]);

  function NoPhoneNumbersState() {
    return (
      <AnimatedEmptyState
        displayCards={<PhoneNumberEmptyDisplayCards />}
        title="No phone numbers yet"
        description="Add your first phone number to start connecting with your AI agents through voice calls"
        actionButton={
          <UIButton size="sm" leftIcon={<Plus />} onClick={handleAddClick} disabled={isMember}>
            Create mobile number
          </UIButton>
        }
      />
    );
  }

  const isNoPhoneNumbersState =
    mobileNumbers?.length === 0 && filteredNumbers.length === 0 && !searchQuery;

  return (
    <div className="h-full min-h-0">
      <div className="flex h-full min-h-0 flex-col overflow-hidden bg-background">
        <div className="flex h-12 w-full items-center gap-2 border-b border-b-black/[0.09] p-2">
          <div className="flex h-7 shrink-0 items-center gap-1.5 overflow-hidden rounded-lg py-1.5 pl-1 pr-1.5">
            <div className="flex size-5 items-center justify-center rounded-md">
              <PhoneIcon className="size-3 text-[#202020]" width={12} height={12} />
            </div>
            <span className="whitespace-nowrap text-[13px] font-medium leading-4 text-[#202020]">
              Mobile Numbers
            </span>
          </div>
          <div className="min-w-0 flex-1">
            <ToolbarSearch
              value={searchQuery}
              onChange={handleSearchChange}
              placeholder="Search mobile numbers"
            />
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <UIButton
              className="h-7"
              size="sm"
              leftIcon={<Plus />}
              onClick={handleAddClick}
              disabled={isMember}
            >
              Create mobile number
            </UIButton>
            <UIButton
              className="h-7"
              size="sm"
              leftIcon={<Plus />}
              onClick={() => {
                setSelectedNumberForWhatsApp(null);
                setIsAddingWhatsAppSender(true);
              }}
              disabled={isMember}
              variant="outline"
            >
              Add WhatsApp Sender
            </UIButton>
          </div>
        </div>
        <div className="min-h-0 flex-1 px-2 pt-2">
          <Table<MobileNumberTableRow>
            data={paginatedRows}
            rowKey="id"
            columns={columns}
            loading={isLoading || !mobileNumbers}
            onRowClick={handleRowClick}
            emptyContent={
              isNoPhoneNumbersState ? (
                <NoPhoneNumbersState />
              ) : (
                <div className="flex flex-col items-center justify-center gap-2 py-16">
                  <SearchX className="h-8 w-8 text-muted-foreground" />
                  <p className="text-sm font-medium">No results found</p>
                  <p className="text-xs text-muted-foreground">Try adjusting your search terms</p>
                </div>
              )
            }
            pagination={
              !isNoPhoneNumbersState ? (
                <PaginationWrapper
                  currentPage={effectivePage}
                  totalPages={totalPages}
                  rowsPerPage={ROWS_PER_PAGE}
                  totalFiltered={tableRows.length}
                  onPageChange={(page) => {
                    setCurrentPage(Math.min(Math.max(1, page), totalPages));
                  }}
                  onRowsPerPageChange={() => {}}
                  entitySingular="mobile number"
                  entityPlural="mobile numbers"
                />
              ) : undefined
            }
          />
        </div>
      </div>

      {isAddingNumber && (
        <CreateNumberDialog
          isOpen={isAddingNumber}
          onClose={handleCloseDialog}
          agents={voiceAgents || []}
          onSuccess={handleSuccess}
          usedAgentIds={usedAgentIds}
        />
      )}

      {isAddingWhatsAppSender && (
        <CreateWhatsAppSenderDialog
          isOpen={isAddingWhatsAppSender}
          onClose={() => {
            setIsAddingWhatsAppSender(false);
            setSelectedNumberForWhatsApp(null);
          }}
          agents={allAgents || []}
          onSuccess={() => {
            setIsAddingWhatsAppSender(false);
            setSelectedNumberForWhatsApp(null);
          }}
          existingNumber={selectedNumberForWhatsApp || undefined}
        />
      )}

      {selectedNumber?.id && (
        <>
          <DeleteNumberDialog
            isOpen={isDeleteDialogOpen}
            onClose={() => {
              setIsDeleteDialogOpen(false);
              setSelectedNumber(null);
            }}
            mobileNumber={{
              id: selectedNumber.id,
              number: selectedNumber.number,
              provider: selectedNumber.provider || Providers.TWILIO,
            }}
          />
          <EditAgentDialog
            isOpen={isEditDialogOpen}
            onClose={() => {
              setIsEditDialogOpen(false);
              setSelectedNumber(null);
            }}
            mobileNumber={selectedNumber}
            agents={voiceAgents || []}
            usedAgentIds={usedAgentIds}
          />
          <ViewDefaultsDialog
            isOpen={isViewDefaultsOpen}
            onClose={() => {
              setIsViewDefaultsOpen(false);
            }}
            values={selectedNumber?.default_initialization_values || {}}
          />
        </>
      )}
    </div>
  );
};

export default withProtectedRoute(MobileNumbersPage, AuthRole.MEMBER);
