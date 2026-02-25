'use client';

import React from 'react';
import { useTeams } from '@/hooks/useTeams';
import {
  useMyTeams,
  useTeamMembers,
  useTeamRepoInfo,
  useCreateTeam,
  useDeleteTeam,
  useAddTeamMember,
  useRemoveTeamMember,
} from '@/app/(dashboard)/teams/page.state';
import { useIsUserInGiga } from '@/hooks/auth/useIsGigaEmployee';
import PageContainer from '@/components/containers/PageContainer';
import PageHeader from '@/components/typography/PageHeader';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Avatar, AvatarFallback } from '@/components/ui/avatar';
import { Skeleton } from '@/components/ui/skeleton';
import { TeamsSkeleton } from '@/components/ui/teams-skeleton';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { ScrollArea } from '@/components/ui/scroll-area';
import {
  Users,
  Crown,
  Calendar,
  Loader2,
  Trash2,
  GitBranch,
  CheckCircle2,
  XCircle,
  MinusCircle,
  AlertCircle,
  Terminal,
  Copy,
} from 'lucide-react';
import { getUserInitials } from '@/utils/string';
import { formatDate } from '@/lib/formatters/formatDate';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Switch } from '@/components/ui/switch';
import { useAtom, useAtomValue } from 'jotai';
import { salesModeAtom } from '@/jotai/dashboard';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { toast } from 'sonner';
import { handleCopyText } from '@/app/utils/userActions/clipboard/copyText';
import { updateTeam, pushToGit, pullFromGit, getJobStatus } from './actions';
import { GitPullResponse, GitSyncItemDetail, GitJobStatus } from '@/types/teams';

const CopyableCodeBlock = ({ title, code }: { title: string; code: string }) => (
  <div>
    <div className="text-xs text-muted-foreground mb-1">{title}</div>
    <div className="flex items-center gap-2 bg-background p-2 rounded border font-mono text-xs">
      <code className="flex-1 break-all">{code}</code>
      <Button
        variant="ghost"
        size="sm"
        className="h-6 w-6 p-0"
        onClick={() => handleCopyText(code, 'Command')}
        title="Copy to clipboard"
      >
        <Copy className="h-3 w-3" />
      </Button>
    </div>
  </div>
);

const TeamsPage = () => {
  const { currentTeam, availableTeams, setActiveTeam, isDefaultTeam, hasTeams } = useTeams();
  const { data: myTeams, isLoading: teamsLoading, error: teamsError } = useMyTeams();
  const {
    data: teamMembers,
    isLoading: membersLoading,
    error: membersError,
  } = useTeamMembers(currentTeam?.id || '');
  const isGigaML = useIsUserInGiga();
  const [salesMode, setSalesMode] = useAtom(salesModeAtom);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [gitBackendEnabled, setGitBackendEnabled] = React.useState(false);
  const [syncJobId, setSyncJobId] = React.useState<string | null>(null);
  const [pullJobId, setPullJobId] = React.useState<string | null>(null);
  const [isSyncing, setIsSyncing] = React.useState(false);
  const [isPulling, setIsPulling] = React.useState(false);
  const [pullResult, setPullResult] = React.useState<GitPullResponse | null>(null);
  const [showPullResultDialog, setShowPullResultDialog] = React.useState(false);
  const { data: repoInfo, isLoading: isLoadingRepoInfo } = useTeamRepoInfo(
    currentTeam?.id || '',
    gitBackendEnabled,
  );

  // Sync switch state with current team's git_sync_enabled value
  React.useEffect(() => {
    if (currentTeam) {
      setGitBackendEnabled(currentTeam.git_sync_enabled ?? false);
    }
    // Reset sync state when switching teams
    setIsSyncing(false);
    setSyncJobId(null);
    setIsPulling(false);
    setPullJobId(null);
  }, [currentTeam]);

  // Build clone command from repoInfo - GitHub format
  const gitCloneCommand = React.useMemo(() => {
    if (!repoInfo?.clone_url_https) return null;
    // GitHub URL format: https://github.com/GigaML/{repo}.git
    return `git clone ${repoInfo.clone_url_https}`;
  }, [repoInfo?.clone_url_https]);

  const sortedTeams = React.useMemo(() => {
    const activeId = currentTeam?.id;
    const list = Array.isArray(myTeams) ? [...myTeams] : [];
    return list.sort((a, b) => {
      const rankA = a.id === activeId ? 0 : a.is_default ? 1 : 2;
      const rankB = b.id === activeId ? 0 : b.is_default ? 1 : 2;
      if (rankA !== rankB) return rankA - rankB;
      return a.name.localeCompare(b.name);
    });
  }, [myTeams, currentTeam?.id]);

  const createTeam = useCreateTeam();
  const deleteTeam = useDeleteTeam();
  const addMember = useAddTeamMember();
  const removeMember = useRemoveTeamMember();

  const [newTeamName, setNewTeamName] = React.useState('');
  const [newTeamDesc, setNewTeamDesc] = React.useState('');
  const [memberUserId, setMemberUserId] = React.useState('');

  const handleCreateTeam = async () => {
    if (!newTeamName.trim()) return;
    createTeam.mutate(
      { name: newTeamName.trim(), description: newTeamDesc.trim() || undefined },
      {
        onSuccess: () => {
          setNewTeamName('');
          setNewTeamDesc('');
        },
      },
    );
  };

  const handleDeleteTeam = async (teamId: string, isDefault: boolean) => {
    if (isDefault) return;
    deleteTeam.mutate(teamId, {
      onSuccess: () => {
        if (currentTeam?.id === teamId) {
          setActiveTeam(null);
        }
      },
    });
  };

  const handleAddMember = async () => {
    if (!currentTeam?.id || !memberUserId.trim()) return;
    addMember.mutate(
      { teamId: currentTeam.id, userId: memberUserId.trim() },
      {
        onSuccess: () => setMemberUserId(''),
      },
    );
  };

  const handleRemoveMember = async (userId: string) => {
    if (!currentTeam?.id) return;
    removeMember.mutate({ teamId: currentTeam.id, userId });
  };

  // Poll for job status
  React.useEffect(() => {
    if (!syncJobId || !isSyncing || !accessToken) return;

    let intervalId: NodeJS.Timeout | null = null;
    let isPolling = false;
    let hasCompleted = false;

    const poll = async () => {
      if (isPolling || hasCompleted) {
        return;
      }

      isPolling = true;

      try {
        const result = await getJobStatus(accessToken, syncJobId);

        if (result.status === GitJobStatus.COMPLETED) {
          hasCompleted = true;
          if (intervalId) clearInterval(intervalId);
          setIsSyncing(false);
          setSyncJobId(null);
          toast.success('Git sync completed successfully');
        } else if (result.status === GitJobStatus.FAILED) {
          hasCompleted = true;
          if (intervalId) clearInterval(intervalId);
          setIsSyncing(false);
          setSyncJobId(null);
          toast.error(`Git sync failed: ${result.message || 'Unknown error'}`);
        } else if (result.status === 'CANCELLED') {
          hasCompleted = true;
          if (intervalId) clearInterval(intervalId);
          setIsSyncing(false);
          setSyncJobId(null);
          toast.info('Git sync was cancelled');
        }
      } catch (error) {
        hasCompleted = true;
        if (intervalId) clearInterval(intervalId);
        setIsSyncing(false);
        setSyncJobId(null);
        toast.error('Failed to check sync status');
      } finally {
        isPolling = false;
      }
    };

    // Poll immediately, then every 2 seconds
    poll();
    intervalId = setInterval(poll, 2000);

    return () => {
      if (intervalId) clearInterval(intervalId);
    };
  }, [syncJobId, isSyncing, accessToken]);

  // Poll for pull job completion
  React.useEffect(() => {
    if (!pullJobId || !isPulling || !accessToken) return;

    let intervalId: NodeJS.Timeout | null = null;
    let isPolling = false;
    let hasCompleted = false;

    const poll = async () => {
      if (isPolling || hasCompleted) {
        return;
      }

      isPolling = true;

      try {
        const result = await getJobStatus(accessToken, pullJobId);

        if (result.status === GitJobStatus.COMPLETED) {
          hasCompleted = true;
          if (intervalId) clearInterval(intervalId);

          // Use summary directly from job status response
          if (result.summary) {
            setPullResult({
              status: result.status,
              message: result.message,
              summary: result.summary,
            });
            setShowPullResultDialog(true);

            const { agents_created, shared_policies_created, shared_code_created, errors } =
              result.summary;
            const totalCreated = agents_created + shared_policies_created + shared_code_created;

            if (errors && errors.length > 0) {
              toast.warning(`Pull completed with ${errors.length} error(s)`);
            } else if (totalCreated > 0) {
              toast.success(`Pull successful: ${totalCreated} item(s) created`);
            } else {
              toast.success('Pull complete: All items up to date');
            }
          } else {
            toast.success('Pull from git completed');
          }

          setIsPulling(false);
          setPullJobId(null);
        } else if (result.status === GitJobStatus.FAILED) {
          hasCompleted = true;
          if (intervalId) clearInterval(intervalId);
          setIsPulling(false);
          setPullJobId(null);
          toast.error(`Pull from git failed: ${result.message || 'Unknown error'}`);
        } else if (result.status === 'CANCELLED') {
          hasCompleted = true;
          if (intervalId) clearInterval(intervalId);
          setIsPulling(false);
          setPullJobId(null);
          toast.info('Pull from git was cancelled');
        }
      } catch (error) {
        hasCompleted = true;
        if (intervalId) clearInterval(intervalId);
        setIsPulling(false);
        setPullJobId(null);
        toast.error('Failed to check pull status');
      } finally {
        isPolling = false;
      }
    };

    // Poll immediately, then every 2 seconds
    poll();
    intervalId = setInterval(poll, 2000);

    return () => {
      if (intervalId) clearInterval(intervalId);
    };
  }, [pullJobId, isPulling, accessToken]);

  const handleGitBackendToggle = async (enabled: boolean) => {
    if (!currentTeam?.id || !accessToken) return;

    try {
      await updateTeam(accessToken, currentTeam.id, { git_sync_enabled: enabled });

      setGitBackendEnabled(enabled);
      toast.success(`Git sync ${enabled ? 'enabled' : 'disabled'}`);
    } catch (error: any) {
      const message = error?.message || 'Failed to update git sync setting';
      toast.error(message);
    }
  };

  const handleSync = async () => {
    if (!currentTeam?.id || !accessToken) return;

    setIsSyncing(true);
    try {
      const response = await pushToGit(accessToken, currentTeam.id);

      setSyncJobId(response.job_id);
      toast.success('Pushing to git...');
    } catch (error: any) {
      setIsSyncing(false);
      const message = error?.message || 'Failed to push to git';
      toast.error(message);
    }
  };

  const handlePull = async () => {
    if (!currentTeam?.id || !accessToken) return;

    setIsPulling(true);
    try {
      const response = await pullFromGit(accessToken, currentTeam.id);

      setPullJobId(response.job_id);
      toast.success('Pulling from git...');
    } catch (error: unknown) {
      setIsPulling(false);
      const message = error instanceof Error ? error.message : 'Failed to pull from git';
      toast.error(message);
    }
  };

  // Initial loading state - show while checking GigaML access and loading initial data
  const isInitialLoading = teamsLoading && !currentTeam;

  // If not GigaML, redirect or show access denied
  if (!isGigaML) {
    return (
      <PageContainer>
        <div className="flex items-center justify-center min-h-[400px]">
          <div className="text-center">
            <h2 className="text-2xl font-semibold mb-2">Access Restricted</h2>
            <p className="text-muted-foreground">
              The team management page is only available for internal use.
            </p>
          </div>
        </div>
      </PageContainer>
    );
  }

  // Show loading state while initial data is being fetched
  if (isInitialLoading) {
    return <TeamsSkeleton />;
  }

  return (
    <div className="h-full overflow-y-auto">
      <PageContainer>
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <PageHeader title="Team Management" />
          </div>

          {/* Current Team Section */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Users className="h-5 w-5" />
                Current Team
              </CardTitle>
              <CardDescription>
                Your active team determines what data and settings you see
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {currentTeam ? (
                <>
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <div>
                        <h3 className="font-medium">{currentTeam.name}</h3>
                      </div>
                      {isDefaultTeam && (
                        <Badge variant="secondary" className="flex items-center gap-1">
                          <Crown className="h-3 w-3" />
                          Default
                        </Badge>
                      )}
                    </div>
                  </div>
                  {/*
                                  Git Sync Tools (GigaML Internal Only)

                                  These tools allow syncing agent configs between
                                  the Django database and GitHub repositories.

                                  Access restrictions:
                                  - Frontend: Teams page is gated to GigaML employees only (isGigaML)
                                  - Backend: Endpoints require INTERNAL_OWNER role
                                */}
                  <div className="flex flex-col gap-3 pt-4 border-t">
                    {/* Internal development indicator */}
                    <div className="flex items-center gap-2">
                      <Badge
                        variant="outline"
                        className="text-xs bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950 dark:text-amber-400 dark:border-amber-800"
                      >
                        <AlertCircle className="h-3 w-3 mr-1" />
                        Internal Dev Tools
                      </Badge>
                      <span className="text-xs text-muted-foreground">
                        Git sync for agent configs (GigaML only)
                      </span>
                    </div>
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-4">
                        <div className="flex items-center gap-2">
                          <GitBranch className="h-4 w-4 text-muted-foreground" />
                          <Label htmlFor="git-backend" className="cursor-pointer">
                            Enable git backend
                          </Label>
                        </div>
                        <Switch
                          id="git-backend"
                          checked={gitBackendEnabled}
                          onCheckedChange={handleGitBackendToggle}
                        />
                      </div>
                      <div className="flex gap-2">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={handleSync}
                          disabled={!gitBackendEnabled || isSyncing}
                          title="Force push Django configs to GitHub (overwrites git changes)"
                        >
                          {isSyncing ? (
                            <>
                              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                              Pushing...
                            </>
                          ) : (
                            <>
                              <svg
                                className="mr-2 h-4 w-4"
                                fill="none"
                                stroke="currentColor"
                                viewBox="0 0 24 24"
                              >
                                <path
                                  strokeLinecap="round"
                                  strokeLinejoin="round"
                                  strokeWidth={2}
                                  d="M7 16V4m0 0L3 8m4-4l4 4m6 0v12m0 0l4-4m-4 4l-4-4"
                                />
                              </svg>
                              Push to Git
                            </>
                          )}
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={handlePull}
                          disabled={!gitBackendEnabled || isPulling}
                          title="Pull and import configs from GitHub to Django"
                        >
                          {isPulling ? (
                            <>
                              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                              Pulling...
                            </>
                          ) : (
                            <>
                              <svg
                                className="mr-2 h-4 w-4"
                                fill="none"
                                stroke="currentColor"
                                viewBox="0 0 24 24"
                              >
                                <path
                                  strokeLinecap="round"
                                  strokeLinejoin="round"
                                  strokeWidth={2}
                                  d="M7 16V4m0 0L3 8m4-4l4 4m6 0v12m0 0l4-4m-4 4l-4-4"
                                  transform="rotate(180 12 12)"
                                />
                              </svg>
                              Pull from Git
                            </>
                          )}
                        </Button>
                      </div>
                    </div>
                    {/* Git Clone Command */}
                    {gitBackendEnabled && (
                      <div className="mt-3 pt-3 border-t border-dashed">
                        <div className="p-4 bg-muted/50 rounded-lg space-y-3">
                          <div className="flex items-center gap-2">
                            <Terminal className="h-4 w-4" />
                            <span className="font-medium text-sm">Clone Repository</span>
                          </div>

                          {isLoadingRepoInfo ? (
                            <div className="flex items-center gap-2 text-xs text-muted-foreground">
                              <Loader2 className="h-3 w-3 animate-spin" />
                              Loading repository info…
                            </div>
                          ) : gitCloneCommand ? (
                            <CopyableCodeBlock
                              title="Clone the GitHub repo"
                              code={gitCloneCommand}
                            />
                          ) : (
                            <div className="text-xs text-muted-foreground italic">
                              Repository will be created on first Push to Git
                            </div>
                          )}
                        </div>
                      </div>
                    )}
                  </div>
                </>
              ) : (
                <div className="text-center py-4">
                  <p className="text-muted-foreground">No team selected</p>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Available Teams Section */}
          <Card>
            <CardHeader>
              <CardTitle>Your Teams</CardTitle>
              <CardDescription>Teams you have access to in this organization</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="mb-4 grid grid-cols-1 md:grid-cols-3 gap-2 items-end">
                <div>
                  <Label className="text-xs">Team name</Label>
                  <Input
                    placeholder="New team name"
                    value={newTeamName}
                    onChange={(e) => setNewTeamName(e.target.value)}
                  />
                </div>
                <div>
                  <Label className="text-xs">Description (optional)</Label>
                  <Input
                    placeholder="Description"
                    value={newTeamDesc}
                    onChange={(e) => setNewTeamDesc(e.target.value)}
                  />
                </div>
                <div>
                  <Button
                    onClick={handleCreateTeam}
                    disabled={createTeam.isPending || !newTeamName.trim()}
                  >
                    {createTeam.isPending ? 'Creating...' : 'Create Team'}
                  </Button>
                </div>
              </div>

              {teamsLoading ? (
                <div className="space-y-3">
                  {[1, 2, 3].map((i) => (
                    <div
                      key={i}
                      className="flex items-center justify-between p-4 border rounded-lg"
                    >
                      <div className="flex items-center gap-3">
                        <div className="space-y-2">
                          <Skeleton className="h-5 w-32" />
                          <Skeleton className="h-4 w-48" />
                        </div>
                        <Skeleton className="h-6 w-16" />
                      </div>
                      <div className="flex items-center gap-4">
                        <Skeleton className="h-4 w-20" />
                        <Skeleton className="h-4 w-24" />
                        <Skeleton className="h-8 w-20" />
                      </div>
                    </div>
                  ))}
                </div>
              ) : teamsError ? (
                <div className="text-center py-8">
                  <p className="text-muted-foreground">
                    Unable to load teams. Please refresh the page or try again later.
                  </p>
                </div>
              ) : myTeams && myTeams?.length > 0 ? (
                <div className="space-y-3">
                  {sortedTeams.map((team) => (
                    <div
                      key={team.id}
                      className="flex items-center justify-between p-4 border rounded-lg"
                    >
                      <div className="flex items-center gap-3">
                        <div>
                          <h4 className="font-medium">{team.name}</h4>
                          {team.description && (
                            <p className="text-sm text-muted-foreground">{team.description}</p>
                          )}
                        </div>
                        {team.is_default && (
                          <Badge variant="secondary" className="flex items-center gap-1">
                            <Crown className="h-3 w-3" />
                            Default
                          </Badge>
                        )}
                      </div>
                      <div className="flex items-center gap-4">
                        <div className="flex items-center gap-1 text-sm text-muted-foreground">
                          <Users className="h-4 w-4" />
                          {team.member_count} members
                        </div>
                        <div className="flex items-center gap-1 text-sm text-muted-foreground">
                          <Calendar className="h-4 w-4" />
                          {formatDate(team.created_at)}
                        </div>
                        <Button
                          variant="destructive"
                          size="sm"
                          disabled={
                            team.is_default || deleteTeam.isPending || currentTeam?.id === team.id
                          }
                          onClick={() => handleDeleteTeam(team.id, team.is_default)}
                        >
                          {currentTeam?.id === team.id ? (
                            'Active'
                          ) : deleteTeam.isPending ? (
                            'Deleting...'
                          ) : (
                            <span className="flex items-center gap-1">
                              <Trash2 className="h-4 w-4" />
                              Delete
                            </span>
                          )}
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-center py-8">
                  <p className="text-muted-foreground">No teams found</p>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Team Members Section */}
          {currentTeam?.id && (
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <div>
                    <CardTitle>Team Members</CardTitle>
                    <CardDescription>Members of {currentTeam.name}</CardDescription>
                  </div>
                  {membersLoading && (
                    <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
                  )}
                </div>
              </CardHeader>
              <CardContent>
                <div className="mb-4 grid grid-cols-1 md:grid-cols-3 gap-2 items-end">
                  <div>
                    <Label className="text-xs">User ID to add</Label>
                    <Input
                      placeholder="user_id"
                      value={memberUserId}
                      onChange={(e) => setMemberUserId(e.target.value)}
                    />
                  </div>
                  <div>
                    <Button
                      onClick={handleAddMember}
                      disabled={addMember.isPending || !memberUserId.trim()}
                    >
                      {addMember.isPending ? 'Adding...' : 'Add Member'}
                    </Button>
                  </div>
                </div>

                {membersLoading ? (
                  <div className="space-y-3">
                    {[1, 2, 3].map((i) => (
                      <div key={i} className="flex items-center gap-3 p-3 border rounded-lg">
                        <Skeleton className="w-10 h-10 rounded-full" />
                        <div className="space-y-2">
                          <Skeleton className="h-4 w-32" />
                          <Skeleton className="h-3 w-48" />
                          <Skeleton className="h-3 w-24" />
                        </div>
                      </div>
                    ))}
                  </div>
                ) : membersError ? (
                  <div className="text-center py-8">
                    <p className="text-muted-foreground">
                      Unable to load team members. Please try again later.
                    </p>
                  </div>
                ) : teamMembers && teamMembers?.members?.length > 0 ? (
                  <div className="space-y-2">
                    {teamMembers.members.map((member) => (
                      <div
                        key={member.user_id}
                        className="flex items-center justify-between gap-3 p-3 border rounded-lg"
                      >
                        <div className="flex items-center gap-3">
                          <div className="w-10 h-10 bg-gradient-to-br from-blue-500 to-purple-600 rounded-full flex items-center justify-center shadow-sm">
                            <span className="text-sm font-semibold text-white">
                              {getUserInitials({
                                userName: member.user_name,
                                userEmail: member.user_email,
                                userId: member.user_id,
                              })}
                            </span>
                          </div>
                          <div>
                            <p className="font-medium">{member.user_name || member.user_id}</p>
                            {member.user_email && (
                              <p className="text-sm text-muted-foreground">{member.user_email}</p>
                            )}
                            <div className="text-sm text-gray-500">
                              Joined {formatDate(member.created_at)}
                            </div>
                          </div>
                        </div>
                        <Button
                          variant="destructive"
                          size="sm"
                          disabled={currentTeam?.is_default || removeMember.isPending}
                          onClick={() => handleRemoveMember(member.user_id)}
                        >
                          {removeMember.isPending ? (
                            'Removing...'
                          ) : (
                            <span className="flex items-center gap-1">
                              <Trash2 className="h-4 w-4" />
                              Remove
                            </span>
                          )}
                        </Button>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="text-center py-8">
                    <p className="text-muted-foreground">No members found</p>
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle>Dashboard Settings</CardTitle>
              <CardDescription>Configure dashboard display settings</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="flex items-center justify-between">
                <div className="space-y-0.5">
                  <Label htmlFor="sales-mode">Sales Mode</Label>
                  <p className="text-sm text-muted-foreground">
                    Show sales targets dashboard instead of regular dashboard
                  </p>
                </div>
                <Switch id="sales-mode" checked={salesMode} onCheckedChange={setSalesMode} />
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Git Pull Results Dialog */}
        <Dialog open={showPullResultDialog} onOpenChange={setShowPullResultDialog}>
          <DialogContent className="max-w-2xl max-h-[80vh]">
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2">
                <GitBranch className="h-5 w-5" />
                Git Pull Results
              </DialogTitle>
              <DialogDescription>Summary of changes imported from git repository</DialogDescription>
            </DialogHeader>
            <ScrollArea className="max-h-[60vh] pr-4">
              {pullResult?.summary && (
                <div className="space-y-6">
                  {/* Summary Stats */}
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                    <SyncStatCard
                      label="Agents"
                      created={pullResult.summary.agents_created}
                      unchanged={pullResult.summary.agents_skipped}
                    />
                    <SyncStatCard
                      label="Policies"
                      created={pullResult.summary.shared_policies_created}
                      unchanged={pullResult.summary.shared_policies_skipped}
                    />
                    <SyncStatCard
                      label="Shared Code"
                      created={pullResult.summary.shared_code_created}
                      unchanged={pullResult.summary.shared_code_skipped}
                    />
                    <SyncStatCard
                      label="Actions"
                      created={pullResult.summary.actions_created}
                      unchanged={pullResult.summary.actions_unchanged}
                      unchangedLabel="unchanged"
                    />
                  </div>

                  {/* Detailed Lists */}
                  {pullResult.summary.details && (
                    <div className="space-y-4">
                      <SyncItemList
                        title="Agents"
                        items={pullResult.summary.details.agents}
                        idField="agent_id"
                      />
                      <SyncItemList
                        title="Shared Policies"
                        items={pullResult.summary.details.shared_policies}
                        idField="template_id"
                      />
                      <SyncItemList
                        title="Shared Code"
                        items={pullResult.summary.details.shared_code}
                        idField="template_id"
                      />
                      <SyncItemList
                        title="Actions"
                        items={pullResult.summary.details.actions}
                        idField="id"
                      />
                    </div>
                  )}

                  {/* Errors */}
                  {pullResult.summary.errors && pullResult.summary.errors.length > 0 && (
                    <div className="space-y-2">
                      <h4 className="text-sm font-semibold text-destructive flex items-center gap-2">
                        <XCircle className="h-4 w-4" />
                        Errors ({pullResult.summary.errors.length})
                      </h4>
                      <div className="space-y-1.5">
                        {pullResult.summary.errors.map((error, index) => (
                          <div
                            key={index}
                            className="p-2.5 bg-destructive/10 border border-destructive/30 rounded-md text-sm"
                          >
                            <div className="flex items-start gap-2">
                              <XCircle className="h-4 w-4 text-destructive mt-0.5 flex-shrink-0" />
                              <div className="flex-1 min-w-0">
                                <div className="font-medium">{error.name || error.id}</div>
                                <div className="text-xs text-muted-foreground mt-0.5">
                                  {error.type} • {error.error}
                                </div>
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Warnings */}
                  {pullResult.summary.warnings && pullResult.summary.warnings.length > 0 && (
                    <div className="space-y-2">
                      <h4 className="text-sm font-semibold text-yellow-600 dark:text-yellow-500 flex items-center gap-2">
                        <AlertCircle className="h-4 w-4" />
                        Warnings ({pullResult.summary.warnings.length})
                      </h4>
                      <div className="space-y-1.5">
                        {pullResult.summary.warnings.map((warning, index) => (
                          <div
                            key={index}
                            className="p-2.5 bg-yellow-50 dark:bg-yellow-950/20 border border-yellow-200 dark:border-yellow-900 rounded-md text-sm"
                          >
                            <div className="flex items-start gap-2">
                              <AlertCircle className="h-4 w-4 text-yellow-600 dark:text-yellow-500 mt-0.5 flex-shrink-0" />
                              <div className="flex-1 min-w-0">
                                <div className="font-medium">
                                  {warning.resource_type}: {warning.resource_id}
                                </div>
                                <div className="text-xs text-muted-foreground mt-0.5">
                                  {warning.message}
                                </div>
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </ScrollArea>
          </DialogContent>
        </Dialog>
      </PageContainer>
    </div>
  );
};

// Helper component for sync stats
const SyncStatCard = ({
  label,
  created,
  unchanged,
  unchangedLabel = 'unchanged',
}: {
  label: string;
  created: number;
  unchanged: number;
  unchangedLabel?: string;
}) => {
  return (
    <div className="p-3 bg-muted/50 rounded-lg">
      <div className="text-xs text-muted-foreground uppercase tracking-wider">{label}</div>
      <div className="mt-1 flex items-center gap-2">
        {created > 0 && (
          <span className="flex items-center gap-1 text-sm text-green-600">
            <CheckCircle2 className="h-3 w-3" />
            {created} new
          </span>
        )}
        {unchanged > 0 && (
          <span className="flex items-center gap-1 text-sm text-muted-foreground">
            <MinusCircle className="h-3 w-3" />
            {unchanged} {unchangedLabel}
          </span>
        )}
        {created === 0 && unchanged === 0 && (
          <span className="text-sm text-muted-foreground">None</span>
        )}
      </div>
    </div>
  );
};

// Helper component for item lists
const SyncItemList = ({
  title,
  items,
  idField,
}: {
  title: string;
  items: GitSyncItemDetail[];
  idField: string;
}) => {
  if (!items || items.length === 0) return null;

  const createdItems = items.filter(
    (item) =>
      item.status === 'created' || item.status === 'new_template' || item.status === 'new_version',
  );
  const unchangedItems = items.filter(
    (item) => item.status === 'unchanged' || item.status === 'updated',
  );

  return (
    <div className="space-y-2">
      <h4 className="text-sm font-semibold flex items-center gap-2">
        {title}
        <Badge variant="secondary" className="text-xs">
          {items.length}
        </Badge>
      </h4>

      {/* Table view - much cleaner */}
      <div className="border rounded-md overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-muted/50">
            <tr>
              <th className="text-left px-3 py-2 font-medium">Status</th>
              <th className="text-left px-3 py-2 font-medium">Name</th>
              <th className="text-left px-3 py-2 font-medium">Version</th>
              <th className="text-left px-3 py-2 font-medium text-muted-foreground text-xs">ID</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {createdItems.map((item, index) => (
              <tr key={`created-${index}`} className="hover:bg-muted/30">
                <td className="px-3 py-2">
                  {item.status === 'new_template' ? (
                    <Badge variant="default" className="bg-blue-600 text-xs">
                      <CheckCircle2 className="h-3 w-3 mr-1" />
                      New Agent
                    </Badge>
                  ) : item.status === 'new_version' ? (
                    <Badge variant="default" className="bg-green-600 text-xs">
                      <CheckCircle2 className="h-3 w-3 mr-1" />
                      New Version
                    </Badge>
                  ) : (
                    <Badge variant="default" className="bg-green-600 text-xs">
                      <CheckCircle2 className="h-3 w-3 mr-1" />
                      New
                    </Badge>
                  )}
                </td>
                <td className="px-3 py-2 font-medium">{item.name || 'Unnamed'}</td>
                <td className="px-3 py-2 text-muted-foreground">
                  {item.version ? `v${item.version}` : '-'}
                </td>
                <td className="px-3 py-2 text-xs text-muted-foreground font-mono truncate max-w-[200px]">
                  {item[idField as keyof GitSyncItemDetail] || '-'}
                </td>
              </tr>
            ))}
            {unchangedItems.map((item, index) => (
              <tr key={`unchanged-${index}`} className="hover:bg-muted/30 opacity-70">
                <td className="px-3 py-2">
                  <Badge variant="secondary" className="text-xs">
                    <MinusCircle className="h-3 w-3 mr-1" />
                    {item.status === 'updated' ? 'Updated' : 'Unchanged'}
                  </Badge>
                </td>
                <td className="px-3 py-2">{item.name || 'Unnamed'}</td>
                <td className="px-3 py-2 text-muted-foreground">
                  {item.version ? `v${item.version}` : '-'}
                </td>
                <td className="px-3 py-2 text-xs text-muted-foreground font-mono truncate max-w-[200px]">
                  {item[idField as keyof GitSyncItemDetail] || '-'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export default TeamsPage;
