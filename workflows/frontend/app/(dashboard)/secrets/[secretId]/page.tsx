'use client';

import React, { useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { format } from 'date-fns';
import {
  ArrowLeft,
  KeyRound,
  RefreshCw,
  XCircle,
  CheckCircle,
  Eye,
  EyeOff,
  Loader2,
} from 'lucide-react';

import PageContainer from '@/components/containers/PageContainer';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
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
import { AuthRole } from '@/types/auth';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import useIsLeastRole from '@/hooks/auth/useIsLeastRole';

import {
  useSecretDetail,
  useSecretAuditLogs,
  useRotateSecret,
  useDisableSecret,
  useEnableSecret,
} from '../page.state';
import { AuditLogTimeline } from '../components/AuditLogTimeline';
import { SecretStatusBadge } from '../components/SecretStatusBadge';
import type { Secret } from '../types';

// =============================================================================
// Rotate Secret Dialog
// =============================================================================

interface RotateSecretDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  secret: Secret;
}

function RotateSecretDialog({ open, onOpenChange, secret }: RotateSecretDialogProps) {
  const [value, setValue] = useState('');
  const [showValue, setShowValue] = useState(false);
  const rotateMutation = useRotateSecret();

  const canSubmit = value.length > 0 && !rotateMutation.isPending;

  const handleRotate = async () => {
    if (!canSubmit) return;
    try {
      await rotateMutation.mutateAsync({ secretId: secret.id, value });
      onOpenChange(false);
      setValue('');
      setShowValue(false);
    } catch (e) {
      // keep dialog open on error
    }
  };

  const handleOpenChange = (open: boolean) => {
    onOpenChange(open);
    if (!open) {
      setValue('');
      setShowValue(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-[480px]">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <RefreshCw className="h-5 w-5" />
            Rotate Secret
          </DialogTitle>
          <DialogDescription>
            Enter a new value for <strong>{secret.name}</strong>. The old value will be permanently
            replaced.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-4 py-2">
          <div className="space-y-2">
            <Label htmlFor="new-value">New Value</Label>
            <div className="relative">
              <Input
                id="new-value"
                type={showValue ? 'text' : 'password'}
                placeholder="Enter new secret value"
                value={value}
                onChange={(e) => setValue(e.target.value)}
                className="pr-10"
                autoFocus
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
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => handleOpenChange(false)}>
            Cancel
          </Button>
          <Button onClick={handleRotate} disabled={!canSubmit}>
            {rotateMutation.isPending ? 'Rotating...' : 'Rotate Secret'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

// =============================================================================
// Disable Secret Dialog
// =============================================================================

interface DisableSecretDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  secret: Secret;
}

function DisableSecretDialog({ open, onOpenChange, secret }: DisableSecretDialogProps) {
  const disableMutation = useDisableSecret();

  const handleDisable = async () => {
    try {
      await disableMutation.mutateAsync(secret.id);
      onOpenChange(false);
    } catch (e) {
      // keep dialog open on error
    }
  };

  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Disable secret?</AlertDialogTitle>
          <AlertDialogDescription>
            This will disable <strong>{secret.name}</strong>. The secret will no longer be usable
            until re-enabled. You can re-enable it at any time.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel disabled={disableMutation.isPending}>Cancel</AlertDialogCancel>
          <AlertDialogAction
            onClick={handleDisable}
            disabled={disableMutation.isPending}
            className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
          >
            {disableMutation.isPending ? 'Disabling...' : 'Disable'}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

// =============================================================================
// Enable Secret Dialog
// =============================================================================

interface EnableSecretDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  secret: Secret;
}

function EnableSecretDialog({ open, onOpenChange, secret }: EnableSecretDialogProps) {
  const enableMutation = useEnableSecret();

  const handleEnable = async () => {
    try {
      await enableMutation.mutateAsync(secret.id);
      onOpenChange(false);
    } catch (e) {
      // keep dialog open on error
    }
  };

  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Enable secret?</AlertDialogTitle>
          <AlertDialogDescription>
            This will re-enable <strong>{secret.name}</strong>. The secret will become usable again.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel disabled={enableMutation.isPending}>Cancel</AlertDialogCancel>
          <AlertDialogAction onClick={handleEnable} disabled={enableMutation.isPending}>
            {enableMutation.isPending ? 'Enabling...' : 'Enable'}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

// =============================================================================
// Main Page Component
// =============================================================================

function SecretDetailPage() {
  const params = useParams();
  const router = useRouter();
  const secretId = params.secretId as string;
  const canManageSecrets = useIsLeastRole(AuthRole.ADMIN);

  const { data: secret, isLoading: secretLoading } = useSecretDetail(secretId);
  const { data: auditLogs, isLoading: logsLoading } = useSecretAuditLogs(secretId);

  const [showRotateDialog, setShowRotateDialog] = useState(false);
  const [showDisableDialog, setShowDisableDialog] = useState(false);
  const [showEnableDialog, setShowEnableDialog] = useState(false);

  if (secretLoading) {
    return (
      <PageContainer>
        <div className="flex justify-center items-center py-24">
          <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
        </div>
      </PageContainer>
    );
  }

  if (!secret) {
    return (
      <PageContainer>
        <div className="flex flex-col items-center justify-center py-24 text-center">
          <KeyRound className="h-12 w-12 text-muted-foreground mb-4" />
          <h2 className="text-lg font-medium">Secret not found</h2>
          <p className="text-sm text-muted-foreground mt-2">
            The secret you're looking for doesn't exist or you don't have access.
          </p>
          <Button variant="outline" className="mt-4" onClick={() => router.push('/secrets')}>
            <ArrowLeft className="h-4 w-4 mr-2" />
            Back to Secrets
          </Button>
        </div>
      </PageContainer>
    );
  }

  return (
    <PageContainer>
      <div className="space-y-6">
        {/* Header */}
        <div className="flex items-start justify-between">
          <div className="space-y-1">
            <Button
              variant="ghost"
              size="sm"
              className="mb-2 -ml-2"
              onClick={() => router.push('/secrets')}
            >
              <ArrowLeft className="h-4 w-4 mr-2" />
              Back to Secrets
            </Button>
            <div className="flex items-center gap-3">
              <KeyRound className="h-6 w-6 text-muted-foreground" />
              <h1 className="text-2xl font-semibold">{secret.name}</h1>
              <SecretStatusBadge status={secret.status} />
            </div>
            {secret.description && (
              <p className="text-sm text-muted-foreground mt-1">{secret.description}</p>
            )}
          </div>

          {/* Actions - only show for ADMIN+ */}
          {canManageSecrets && (
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                onClick={() => setShowRotateDialog(true)}
                disabled={secret.status === 'disabled'}
              >
                <RefreshCw className="h-4 w-4 mr-2" />
                Rotate
              </Button>
              {secret.status === 'active' ? (
                <Button variant="outline" onClick={() => setShowDisableDialog(true)}>
                  <XCircle className="h-4 w-4 mr-2" />
                  Disable
                </Button>
              ) : (
                <Button variant="outline" onClick={() => setShowEnableDialog(true)}>
                  <CheckCircle className="h-4 w-4 mr-2" />
                  Enable
                </Button>
              )}
            </div>
          )}
        </div>

        {/* Details Card */}
        <Card>
          <CardHeader>
            <CardTitle>Details</CardTitle>
            <CardDescription>Secret configuration and metadata</CardDescription>
          </CardHeader>
          <CardContent>
            <dl className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
              <div>
                <dt className="text-muted-foreground">Name</dt>
                <dd className="font-medium mt-1">{secret.name}</dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Status</dt>
                <dd className="mt-1">
                  <SecretStatusBadge status={secret.status} />
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Value Hint</dt>
                <dd className="font-mono text-muted-foreground mt-1">{secret.value_hint || '—'}</dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Team</dt>
                <dd className="font-medium mt-1">{secret.team_name || '—'}</dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Created By</dt>
                <dd className="font-medium mt-1">{secret.created_by_name || '—'}</dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Created At</dt>
                <dd className="font-medium mt-1">
                  {secret.created_at ? format(new Date(secret.created_at), 'PPp') : '—'}
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Last Updated</dt>
                <dd className="font-medium mt-1">
                  {secret.updated_at ? format(new Date(secret.updated_at), 'PPp') : '—'}
                </dd>
              </div>
              {secret.description && (
                <div className="md:col-span-2">
                  <dt className="text-muted-foreground">Description</dt>
                  <dd className="font-medium mt-1">{secret.description}</dd>
                </div>
              )}
            </dl>
          </CardContent>
        </Card>

        {/* Audit Log Card */}
        <Card>
          <CardHeader>
            <CardTitle>Audit Log</CardTitle>
            <CardDescription>History of changes to this secret</CardDescription>
          </CardHeader>
          <CardContent>
            <AuditLogTimeline logs={auditLogs || []} isLoading={logsLoading} />
          </CardContent>
        </Card>
      </div>

      {/* Dialogs */}
      <RotateSecretDialog
        open={showRotateDialog}
        onOpenChange={setShowRotateDialog}
        secret={secret}
      />
      <DisableSecretDialog
        open={showDisableDialog}
        onOpenChange={setShowDisableDialog}
        secret={secret}
      />
      <EnableSecretDialog
        open={showEnableDialog}
        onOpenChange={setShowEnableDialog}
        secret={secret}
      />
    </PageContainer>
  );
}

export default withProtectedRoute(SecretDetailPage, AuthRole.MEMBER);
