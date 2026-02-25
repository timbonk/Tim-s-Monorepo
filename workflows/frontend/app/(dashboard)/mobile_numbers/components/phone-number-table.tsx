'use client';

import { EmptyCard } from '@/app/components/cards/emptyCard';
import { MobileNumber, Providers } from '../types';
import DeleteNumberDialog from './dialogs/delete-number-dialog';
import { AgentTemplate } from '@/app/(dashboard)/agents/types';
import Loading from '@/app/components/base/loading';
import { APP_ROUTES } from '@/app/routes';
import { Button } from '@/components/ui/button';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { activeOrgTokenAtom, orgConfigsAtom } from '@/jotai/auth';
import { useAtom, useAtomValue } from 'jotai';
import { Trash2, PhoneCall, PenSquare } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import EditAgentDialog from './dialogs/edit-agent-dialog';
import { formatPhoneNumber } from '@/lib/formatters/formatPhoneNumber';
import { AgentDetailFiles, AgentDetailFolders } from '../../agents/types';

interface PhoneNumberTableProps {
  mobileNumbers: MobileNumber[];
  agents: AgentTemplate[];
  isLoading: boolean;
  usedAgentIds: string[];
}

const PhoneNumberTable = ({
  mobileNumbers,
  agents,
  isLoading,
  usedAgentIds,
}: PhoneNumberTableProps) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [selectedNumber, setSelectedNumber] = useState<MobileNumber | null>(null);
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false);
  const [isEditDialogOpen, setIsEditDialogOpen] = useState(false);
  const orgConfigs = useAtomValue(orgConfigsAtom);
  const router = useRouter();

  if (isLoading || !mobileNumbers) {
    return (
      <div className="flex justify-center items-center min-h-[200px]">
        <Loading type="app" />
      </div>
    );
  }

  if (mobileNumbers.length === 0) {
    return (
      <EmptyCard
        header="No phone numbers yet"
        description="Add your first phone number to start connecting with your AI agents through voice calls"
        icon={PhoneCall}
      />
    );
  }

  async function navToAgentDetail(agentId: string) {
    if (!accessToken) return;

    router.push(
      APP_ROUTES.AGENTS.DETAIL.TAB(
        AgentDetailFolders.POLICIES + '_' + AgentDetailFiles.RULES,
        agentId,
      ),
    );
  }

  return (
    <div>
      <div className="space-y-6 w-full">
        <div className="rounded-xl border border-muted-foreground/10 overflow-hidden">
          <Table>
            <TableHeader>
              <TableRow className="bg-background-secondary">
                <TableHead className="pl-4 w-[180px] whitespace-nowrap">Phone Number</TableHead>
                <TableHead className="w-[200px] whitespace-nowrap">Agent Name</TableHead>
                <TableHead className="w-[400px] whitespace-nowrap">Agent ID</TableHead>
                <TableHead className="w-[50px] whitespace-nowrap">Version</TableHead>
                <TableHead className="w-[100px] whitespace-nowrap">Provider</TableHead>
                <TableHead className="w-[100px] text-left pl-4">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {mobileNumbers.map((number) => (
                <TableRow key={number.id}>
                  <TableCell className="pl-4 whitespace-nowrap">
                    {formatPhoneNumber(number.number)}
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    {number.agent_id ? (
                      <Button
                        variant="link"
                        onClick={() => navToAgentDetail(number.agent_id as string)}
                        className="p-0 h-auto"
                      >
                        {number.agent_name || 'Unknown Agent'}
                      </Button>
                    ) : (
                      'Unassigned'
                    )}
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    {number.agent_id ? (
                      <Button
                        variant="link"
                        onClick={() => navToAgentDetail(number.agent_id as string)}
                        className="text-blue-600 hover:underline p-0 h-auto"
                      >
                        {number.agent_id}
                      </Button>
                    ) : (
                      'Unassigned'
                    )}
                  </TableCell>
                  <TableCell>
                    {number.agent_version != null ? `v${number.agent_version}` : 'Draft'}
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    {number.provider
                      ? number.provider === Providers.TWILIO
                        ? 'Twilio'
                        : 'Telnyx'
                      : 'Unknown'}
                  </TableCell>
                  <TableCell className="flex items-center justify-start gap-2 pr-4">
                    {number.id && (
                      <>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="opacity-50 hover:opacity-100"
                          onClick={() => {
                            setSelectedNumber(number);
                            setIsEditDialogOpen(true);
                          }}
                        >
                          <PenSquare className="h-4 w-4" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="opacity-50 hover:opacity-100"
                          onClick={() => {
                            setSelectedNumber(number);
                            setIsDeleteDialogOpen(true);
                          }}
                        >
                          <Trash2 className="h-4 w-4 text-destructive" />
                        </Button>
                      </>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </div>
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
            agents={agents}
            usedAgentIds={usedAgentIds}
          />
        </>
      )}
    </div>
  );
};

export default PhoneNumberTable;
