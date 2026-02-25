'use client';

import { useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { Skeleton } from '@/components/ui/skeleton';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Plus, Pencil, Trash2, AlertTriangle, Mail } from 'lucide-react';
import type { Domain, EmailRoute } from '@/app/(dashboard)/external/domains/types';
import { useEmailRoutes, useDeleteEmailRoute } from '../page.state';
import { AddRouteDialog } from './add-route-dialog';
import { DeleteRouteDialog } from './delete-route-dialog';
import Link from 'next/link';

interface EmailRoutesSectionProps {
  domain: Domain;
}

export const EmailRoutesSection = ({ domain }: EmailRoutesSectionProps) => {
  const isVerified = domain.status === 'verified';
  const teamScoped = Boolean(domain.team_id);

  const { data: routesData, isLoading } = useEmailRoutes({
    domainId: domain.id,
    teamId: domain.team_id,
  });
  const deleteMutation = useDeleteEmailRoute(teamScoped);

  const routes = routesData?.routes || [];

  // Dialog states
  const [showAddDialog, setShowAddDialog] = useState(false);
  const [editingRoute, setEditingRoute] = useState<EmailRoute | null>(null);
  const [deletingRoute, setDeletingRoute] = useState<EmailRoute | null>(null);

  const handleEdit = (route: EmailRoute) => {
    setEditingRoute(route);
    setShowAddDialog(true);
  };

  const handleDelete = async () => {
    if (!deletingRoute) return;
    await deleteMutation.mutateAsync(deletingRoute.id);
    setDeletingRoute(null);
  };

  const handleAddDialogClose = (open: boolean) => {
    setShowAddDialog(open);
    if (!open) {
      setEditingRoute(null);
    }
  };

  // Build full email address from local part + domain
  const getFullEmail = (email: string) => {
    const localPart = email.includes('@') ? email.split('@')[0] : email;
    return `${localPart}@${domain.name}`;
  };

  // Get version display text
  const getVersionDisplay = (route: EmailRoute) => {
    if (!route.agent_id) {
      return 'Live';
    }
    // If we have an agent_id, it's pinned
    return 'Pinned';
  };

  return (
    <>
      <Card className="border-border/70">
        <CardHeader>
          <CardTitle className="flex items-center justify-between gap-4 text-base">
            <div className="flex items-center gap-2">
              <Mail className="h-4 w-4" />
              <span>Email routes</span>
            </div>
            <Button size="sm" disabled={!isVerified} onClick={() => setShowAddDialog(true)}>
              <Plus className="mr-1 h-4 w-4" />
              Add route
            </Button>
          </CardTitle>
        </CardHeader>
        <CardContent>
          {!isVerified ? (
            <Alert variant="default" className="border-amber-500/50 bg-amber-500/10">
              <AlertTriangle className="h-4 w-4 text-amber-500" />
              <AlertDescription className="text-amber-700 dark:text-amber-400">
                Verify this domain before configuring email routes.
              </AlertDescription>
            </Alert>
          ) : isLoading ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : routes.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-8 text-center">
              <Mail className="mb-3 h-10 w-10 text-muted-foreground/50" />
              <p className="text-sm text-muted-foreground">No email routes configured yet.</p>
              <p className="mt-1 text-xs text-muted-foreground/70">
                Add a route to start handling inbound emails with an agent.
              </p>
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Email</TableHead>
                  <TableHead>Agent</TableHead>
                  <TableHead>Version</TableHead>
                  <TableHead>From name</TableHead>
                  <TableHead className="w-[100px]">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {routes.map((route) => (
                  <TableRow key={route.id}>
                    <TableCell className="font-medium">{getFullEmail(route.email)}</TableCell>
                    <TableCell>
                      {route.agent_template_id ? (
                        <Link
                          href={`/agents/${route.agent_template_id}`}
                          className="text-primary hover:underline"
                        >
                          {route.agent_template_name || 'Unknown agent'}
                        </Link>
                      ) : (
                        <span className="text-muted-foreground">—</span>
                      )}
                    </TableCell>
                    <TableCell>
                      <span
                        className={
                          route.agent_id
                            ? 'text-muted-foreground'
                            : 'text-green-600 dark:text-green-500'
                        }
                      >
                        {getVersionDisplay(route)}
                      </span>
                    </TableCell>
                    <TableCell>
                      {route.from_name || <span className="text-muted-foreground">—</span>}
                    </TableCell>
                    <TableCell>
                      <div className="flex items-center gap-1">
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-8 w-8"
                          onClick={() => handleEdit(route)}
                        >
                          <Pencil className="h-4 w-4" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-8 w-8 text-destructive hover:text-destructive"
                          onClick={() => setDeletingRoute(route)}
                        >
                          <Trash2 className="h-4 w-4" />
                        </Button>
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      {/* Add/Edit Dialog */}
      <AddRouteDialog
        open={showAddDialog}
        onOpenChange={handleAddDialogClose}
        domain={domain}
        existingRoute={editingRoute}
      />

      {/* Delete Confirmation Dialog */}
      <DeleteRouteDialog
        open={Boolean(deletingRoute)}
        onOpenChange={(open) => !open && setDeletingRoute(null)}
        route={deletingRoute}
        onConfirm={handleDelete}
        isDeleting={deleteMutation.isPending}
      />
    </>
  );
};
