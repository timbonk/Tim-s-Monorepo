'use client';

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import PageContainer from '@/components/containers/PageContainer';
import PageHeader from '@/components/typography/PageHeader';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Separator } from '@/components/ui/separator';
import { Skeleton } from '@/components/ui/skeleton';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog';
import {
  ArrowLeft,
  RefreshCw,
  Trash2,
  ShieldCheck,
  AlertTriangle,
  Mail,
  Globe,
} from 'lucide-react';
import PageSectionTab, { TabOption } from '@/components/navigation/tabs/PageSectionTab';
import type { Domain } from '@/app/(dashboard)/external/domains/types';
import { DomainStatusBadge } from '@/app/components/badges/domain-status-badge';
import { DomainRecordsSection } from '../components/domain-records-section';
import { EmailRoutesSection } from '../components/email-routes-section';
import { useDomainDetail, useDeleteDomain, useRefreshDomain, useVerifyDomain } from '../page.state';
import { AuthRole } from '@/types/auth';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import { formatDistanceToNow } from 'date-fns';
import { toast } from 'sonner';

interface DomainDetailPageProps {
  params: {
    domainId: string;
  };
}

const DomainDetailPage = ({ params }: DomainDetailPageProps) => {
  const router = useRouter();
  const domainId = params.domainId;

  const { data: domain, isLoading, isFetching } = useDomainDetail(domainId);
  const verifyMutation = useVerifyDomain(Boolean(domain?.team_id));
  const refreshMutation = useRefreshDomain(Boolean(domain?.team_id));
  const deleteMutation = useDeleteDomain(Boolean(domain?.team_id));

  const [showDeleteDialog, setShowDeleteDialog] = useState(false);
  const [activeTab, setActiveTab] = useState<'routes' | 'dns'>('routes');

  const tabOptions: TabOption[] = [
    { id: 'routes', label: 'Email Routes', icon: <Mail className="h-4 w-4" /> },
    { id: 'dns', label: 'DNS Configuration', icon: <Globe className="h-4 w-4" /> },
  ];

  const handleVerify = async () => {
    if (!domain) return;
    try {
      await verifyMutation.mutateAsync(domain.id);
    } catch (e: any) {
      const message = e?.error || e?.message || 'Failed to verify domain';
      toast.error(message);
    }
  };

  const handleRefresh = async () => {
    if (!domain) return;
    try {
      await refreshMutation.mutateAsync(domain.id);
    } catch (e: any) {
      const message = e?.error || e?.message || 'Failed to refresh domain';
      toast.error(message);
    }
  };

  const handleDelete = async () => {
    if (!domain) return;
    try {
      const resp = await deleteMutation.mutateAsync(domain.id);
      if (resp.warning) toast.warning(resp.warning);
      router.push('/external/domains');
    } catch (e: any) {
      const message = e?.error || e?.message || 'Failed to delete domain';
      toast.error(message);
    }
  };

  const isVerified = domain?.status === 'verified';
  const scopeLabel = domain?.team_id ? 'Team-scoped' : 'Org-wide';

  return (
    <PageContainer>
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Button
            variant="ghost"
            size="icon"
            className="h-8 w-8"
            onClick={() => router.push('/external/domains')}
          >
            <ArrowLeft className="h-4 w-4" />
          </Button>
          <PageHeader
            title={domain?.name || 'Domain details'}
            subtitle={
              domain
                ? `${scopeLabel} • Region ${domain.region || 'us-east-1'}${
                    domain.created_at
                      ? ` • Created ${formatDistanceToNow(new Date(domain.created_at), {
                          addSuffix: true,
                        })}`
                      : ''
                  }`
                : 'Loading domain details...'
            }
          />
        </div>
        <div className="flex items-center gap-2">
          <Button
            size="sm"
            variant="outline"
            onClick={handleRefresh}
            disabled={isLoading || !domain || refreshMutation.isPending}
            className="gap-1"
          >
            <RefreshCw className="h-4 w-4" />
            {refreshMutation.isPending ? 'Refreshing' : 'Refresh'}
          </Button>
          {!isVerified && (
            <Button
              size="sm"
              variant="default"
              onClick={handleVerify}
              disabled={isLoading || !domain || verifyMutation.isPending}
            >
              {verifyMutation.isPending ? 'Verifying…' : 'Verify now'}
            </Button>
          )}
          <Button
            size="sm"
            variant="destructive"
            className="gap-1"
            onClick={() => setShowDeleteDialog(true)}
            disabled={isLoading || !domain || deleteMutation.isPending}
          >
            <Trash2 className="h-4 w-4" />
            Delete
          </Button>
        </div>
      </div>

      <Separator className="my-4" />

      {isLoading && !domain ? (
        <div className="space-y-4">
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-64 w-full" />
        </div>
      ) : domain ? (
        <div className="space-y-6">
          {/* Tab Navigation */}
          <PageSectionTab
            tabs={tabOptions}
            activeTab={activeTab}
            onChange={(id) => setActiveTab(id as 'routes' | 'dns')}
          />

          {/* Email Routes Tab */}
          {activeTab === 'routes' && <EmailRoutesSection domain={domain} />}

          {/* DNS Configuration Tab */}
          {activeTab === 'dns' && (
            <div className="space-y-6">
              <Card className="border-border/70">
                <CardHeader>
                  <CardTitle className="flex items-center justify-between gap-4 text-base">
                    <span>Domain status</span>
                    <span className="text-xs font-normal text-muted-foreground">
                      {domain.last_synced_at
                        ? `Last synced ${formatDistanceToNow(new Date(domain.last_synced_at), {
                            addSuffix: true,
                          })}`
                        : 'Not yet synced'}
                    </span>
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div className="flex flex-wrap items-center gap-3">
                    <DomainStatusBadge status={domain.status} />
                    <div className="flex items-center gap-2 text-xs text-muted-foreground">
                      {domain.verified_at ? (
                        <>
                          <ShieldCheck className="h-4 w-4 text-emerald-400" />
                          <span>
                            Verified{' '}
                            {formatDistanceToNow(new Date(domain.verified_at), { addSuffix: true })}
                          </span>
                        </>
                      ) : (
                        <>
                          <AlertTriangle className="h-4 w-4 text-amber-400" />
                          <span>Not verified yet</span>
                        </>
                      )}
                    </div>
                  </div>
                  {domain.capabilities && (
                    <div className="flex flex-wrap gap-4 text-xs text-muted-foreground">
                      {domain.capabilities.sending && (
                        <span>
                          Sending:{' '}
                          <strong className="font-medium text-foreground">
                            {String(domain.capabilities.sending)}
                          </strong>
                        </span>
                      )}
                      {domain.capabilities.receiving && (
                        <span>
                          Receiving:{' '}
                          <strong className="font-medium text-foreground">
                            {String(domain.capabilities.receiving)}
                          </strong>
                        </span>
                      )}
                      {domain.custom_return_path && (
                        <span>
                          Return path:{' '}
                          <strong className="font-medium text-foreground">
                            {domain.custom_return_path}
                          </strong>
                        </span>
                      )}
                    </div>
                  )}
                </CardContent>
              </Card>

              <Card className="border-border/70">
                <CardHeader>
                  <CardTitle className="text-base">DNS records</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <DomainRecordsSection records={domain.records || []} />
                </CardContent>
              </Card>
            </div>
          )}
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">Domain not found.</p>
      )}

      {isFetching && !isLoading && (
        <p className="mt-2 text-xs text-muted-foreground">Refreshing…</p>
      )}

      <AlertDialog open={showDeleteDialog} onOpenChange={setShowDeleteDialog}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete domain?</AlertDialogTitle>
            <AlertDialogDescription>
              This will remove the domain locally and attempt to delete it in Resend. You can
              recreate it later if needed.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deleteMutation.isPending}>Cancel</AlertDialogCancel>
            <AlertDialogAction
              onClick={handleDelete}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
              disabled={deleteMutation.isPending}
            >
              {deleteMutation.isPending ? 'Deleting...' : 'Delete'}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </PageContainer>
  );
};

export default withProtectedRoute(DomainDetailPage, AuthRole.ADMIN);
