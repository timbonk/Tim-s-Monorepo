'use client';

import { useEffect, useMemo, useState } from 'react';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import {
  getSlackRoutes,
  listSlackChannels,
  setSlackDefaultRoute,
  upsertSlackChannelRoute,
  deleteSlackChannelRoute,
} from '@/api/triggers';
import { useAgentTemplates } from '@/app/(dashboard)/intents/page.state';
import { useAgentVersions as useTemplateVersions } from '@/app/(dashboard)/agents/page.state';
import { AgentTemplate, AgentVersionResponse } from '@/app/(dashboard)/agents/types';
import { Button } from '@/components/ui/button';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Input } from '@/components/ui/input';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Separator } from '@/components/ui/separator';
import { Label } from '@/components/ui/label';
import { Trash2, Plus, RefreshCcw, Hash, User } from 'lucide-react';
import { Card } from '@/components/ui/card';
import {
  SlackRoute,
  SlackRoutesResponse,
  SlackChannelsResponse,
} from '@/app/(dashboard)/external/types';

export const SlackRoutingManager = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const { data: agentTemplatesData } = useAgentTemplates();
  const agentTemplates: AgentTemplate[] = agentTemplatesData?.agent_templates || [];

  const [loading, setLoading] = useState(false);
  const [routes, setRoutes] = useState<SlackRoutesResponse>({});

  const [channels, setChannels] = useState<SlackChannelsResponse['channels']>([]);
  const [channelQuery, setChannelQuery] = useState('');
  const [channelsLoading, setChannelsLoading] = useState(false);

  const [defaultTemplateId, setDefaultTemplateId] = useState<string | undefined>(
    routes?.default_route?.agent_template_id,
  );
  const [defaultVersionMode, setDefaultVersionMode] = useState<'live' | 'version'>(
    routes?.default_route?.agent_id ? 'version' : 'live',
  );
  const [defaultVersionId, setDefaultVersionId] = useState<string | undefined>(
    routes?.default_route?.agent_id || undefined,
  );

  // Personal DM state
  const [dmTemplateId, setDmTemplateId] = useState<string | undefined>(undefined);
  const [dmVersionMode, setDmVersionMode] = useState<'live' | 'version'>('live');
  const [dmVersionId, setDmVersionId] = useState<string | undefined>(undefined);

  async function refreshRoutes() {
    if (!accessToken) return;
    setLoading(true);
    try {
      const data = await getSlackRoutes(accessToken);
      setRoutes(data);
    } catch (e) {
      // noop
    } finally {
      setLoading(false);
    }
  }

  async function refreshChannels() {
    if (!accessToken) return;
    setChannelsLoading(true);
    try {
      const data = await listSlackChannels(accessToken, {
        types: 'public_channel,private_channel',
        limit: 500,
        q: channelQuery || undefined,
      });
      setChannels(data.channels || []);
    } catch (e) {
      // noop
    } finally {
      setChannelsLoading(false);
    }
  }

  useEffect(() => {
    refreshRoutes();
  }, [accessToken]);

  useEffect(() => {
    refreshChannels();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [accessToken, channelQuery]);

  const defaultAgentTemplates = useMemo(() => {
    // Slack should map to chat agents
    return agentTemplates.filter((t) => t.agent_type === 'CHAT');
  }, [agentTemplates]);

  // Keep default selection in sync with fetched routes
  useEffect(() => {
    setDefaultTemplateId(routes?.default_route?.agent_template_id);
    setDefaultVersionMode(routes?.default_route?.agent_id ? 'version' : 'live');
    setDefaultVersionId(routes?.default_route?.agent_id || undefined);
  }, [routes?.default_route?.agent_template_id, routes?.default_route?.agent_id]);

  // Keep personal DM selection in sync with fetched routes
  useEffect(() => {
    const dm = routes?.self_dm_route;
    setDmTemplateId(dm?.agent_template_id || undefined);
    setDmVersionMode(dm?.agent_id ? 'version' : 'live');
    setDmVersionId(dm?.agent_id || undefined);
  }, [routes?.self_dm_route?.agent_template_id, routes?.self_dm_route?.agent_id]);

  const { data: defaultVersionsData } = useTemplateVersions(defaultTemplateId, 1);
  const defaultVersions = useMemo(() => defaultVersionsData?.agents || [], [defaultVersionsData]);

  const { data: dmVersionsData } = useTemplateVersions(dmTemplateId, 1);
  const dmVersions = useMemo(() => dmVersionsData?.agents || [], [dmVersionsData]);

  async function handleSaveDefault() {
    if (!accessToken || !defaultTemplateId) return;
    await setSlackDefaultRoute(accessToken, {
      agent_template_id: defaultTemplateId,
      agent_id: defaultVersionMode === 'version' ? defaultVersionId : undefined,
    });
    await refreshRoutes();
  }

  async function handleSavePersonalDM() {
    if (!accessToken || !dmTemplateId) return;
    await upsertSlackChannelRoute(accessToken, {
      for_self: true,
      agent_template_id: dmTemplateId,
      agent_id: dmVersionMode === 'version' ? dmVersionId : undefined,
    });
    await refreshRoutes();
  }

  async function handleDeletePersonalDM() {
    if (!accessToken) return;
    await deleteSlackChannelRoute(accessToken, { for_self: true });
    await refreshRoutes();
  }

  function ChannelRow({ route }: { route: SlackRoute }) {
    const [selectedTemplateId, setSelectedTemplateId] = useState<string>(route.agent_template_id);
    const [versionMode, setVersionMode] = useState<'live' | 'version'>(
      route.agent_id ? 'version' : 'live',
    );
    const [selectedVersionId, setSelectedVersionId] = useState<string | undefined>(
      route.agent_id || undefined,
    );
    const [isDirty, setIsDirty] = useState(false);

    const { data: versionsData } = useTemplateVersions(selectedTemplateId, 1);
    const versions = useMemo(() => versionsData?.agents || [], [versionsData]);

    // Track if values have changed
    useEffect(() => {
      const hasChanged =
        selectedTemplateId !== route.agent_template_id ||
        (versionMode === 'version' ? selectedVersionId : null) !== route.agent_id;
      setIsDirty(hasChanged);
    }, [selectedTemplateId, versionMode, selectedVersionId, route]);

    async function handleSave() {
      if (!accessToken) return;
      await upsertSlackChannelRoute(accessToken, {
        channel_id: route.channel_id!,
        channel_name: route.channel_name || undefined,
        agent_template_id: selectedTemplateId,
        agent_id: versionMode === 'version' ? selectedVersionId : undefined,
      });
      await refreshRoutes();
    }

    async function handleDelete() {
      if (!accessToken || !route.channel_id) return;
      await deleteSlackChannelRoute(accessToken, route.channel_id);
      await refreshRoutes();
    }

    return (
      <div className="group relative flex items-center gap-4 p-4 hover:bg-muted/50 transition-colors">
        <div className="flex items-center gap-2 flex-shrink-0 w-[200px]">
          <div className="flex h-8 w-8 items-center justify-center rounded-md bg-muted flex-shrink-0">
            <Hash className="h-4 w-4 text-muted-foreground" />
          </div>
          <div className="flex-1 min-w-0">
            <div className="font-medium text-sm truncate">
              {route.channel_name || route.channel_id}
            </div>
            <div className="text-xs text-muted-foreground truncate">ID: {route.channel_id}</div>
          </div>
        </div>

        <div className="flex-1 grid grid-cols-2 gap-3 min-w-0">
          <Select
            value={selectedTemplateId}
            onValueChange={(id) => {
              setSelectedTemplateId(id);
              setSelectedVersionId(undefined);
              setVersionMode('live');
            }}
          >
            <SelectTrigger className="h-9">
              <SelectValue placeholder="Select agent" />
            </SelectTrigger>
            <SelectContent>
              <ScrollArea className="h-[200px]">
                {defaultAgentTemplates.map((a) => (
                  <SelectItem key={a.id} value={a.id}>
                    {a.name}
                  </SelectItem>
                ))}
              </ScrollArea>
            </SelectContent>
          </Select>

          <Select
            value={versionMode === 'live' ? '__live__' : selectedVersionId || ''}
            onValueChange={(val) => {
              if (val === '__live__') {
                setVersionMode('live');
                setSelectedVersionId(undefined);
              } else {
                setVersionMode('version');
                setSelectedVersionId(val);
              }
            }}
          >
            <SelectTrigger className="h-9">
              <SelectValue placeholder="Select version" />
            </SelectTrigger>
            <SelectContent>
              <ScrollArea className="h-[200px]">
                <SelectItem value="__live__">Follow live version</SelectItem>
                {versions.map((v) => (
                  <SelectItem key={v.id} value={v.id}>
                    {v.version == null ? 'Draft' : `Version ${v.version}`}
                    {v.is_live ? ' (live)' : ''}
                  </SelectItem>
                ))}
              </ScrollArea>
            </SelectContent>
          </Select>
        </div>

        <div className="flex items-center gap-2 opacity-0 group-hover:opacity-100 transition-opacity">
          {isDirty && (
            <Button size="sm" variant="default" onClick={handleSave}>
              Save
            </Button>
          )}
          <Button size="sm" variant="ghost" onClick={handleDelete}>
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4 -mx-2">
      <div className="flex items-center justify-between px-2">
        <h3 className="text-sm font-medium">Slack Routing</h3>
        <Button variant="ghost" size="sm" onClick={refreshRoutes} disabled={loading}>
          <RefreshCcw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
        </Button>
      </div>

      {/* Default Agent Card */}
      <Card className="overflow-hidden">
        <div className="bg-muted/30 p-4 border-b flex items-start justify-between">
          <div>
            <h4 className="text-sm font-medium">Default Agent</h4>
            <p className="text-xs text-muted-foreground mt-1">
              This agent handles messages in channels without specific mappings
            </p>
          </div>
          <Button onClick={handleSaveDefault} disabled={!defaultTemplateId} size="sm">
            Save
          </Button>
        </div>
        <div className="p-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 items-end">
            <div>
              <Label className="text-xs font-medium mb-1.5">Agent</Label>
              <Select
                value={defaultTemplateId}
                onValueChange={(id) => {
                  setDefaultTemplateId(id);
                  setDefaultVersionMode('live');
                  setDefaultVersionId(undefined);
                }}
              >
                <SelectTrigger className="h-9">
                  <SelectValue placeholder="Select agent" />
                </SelectTrigger>
                <SelectContent>
                  <ScrollArea className="h-[200px]">
                    {defaultAgentTemplates.map((a) => (
                      <SelectItem key={a.id} value={a.id}>
                        {a.name}
                      </SelectItem>
                    ))}
                  </ScrollArea>
                </SelectContent>
              </Select>
            </div>

            <div>
              <Label className="text-xs font-medium mb-1.5">Version</Label>
              <Select
                value={defaultVersionMode === 'live' ? '__live__' : defaultVersionId || ''}
                onValueChange={(val) => {
                  if (val === '__live__') {
                    setDefaultVersionMode('live');
                    setDefaultVersionId(undefined);
                  } else {
                    setDefaultVersionMode('version');
                    setDefaultVersionId(val);
                  }
                }}
                disabled={!defaultTemplateId}
              >
                <SelectTrigger className="h-9">
                  <SelectValue placeholder="Select version" />
                </SelectTrigger>
                <SelectContent>
                  <ScrollArea className="h-[200px]">
                    <SelectItem value="__live__">Follow live version</SelectItem>
                    {defaultVersions.map((v) => (
                      <SelectItem key={v.id} value={v.id}>
                        {v.version == null ? 'Draft' : `Version ${v.version}`}
                        {v.is_live ? ' (live)' : ''}
                      </SelectItem>
                    ))}
                  </ScrollArea>
                </SelectContent>
              </Select>
            </div>
          </div>
        </div>
      </Card>

      {/* Personal DM Agent Card */}
      <Card className="overflow-hidden">
        <div className="bg-muted/30 p-4 border-b">
          <div className="flex items-start gap-3">
            <div className="mt-0.5 h-8 w-8 flex items-center justify-center rounded-md bg-muted">
              <User className="h-4 w-4 text-muted-foreground" />
            </div>
            <div>
              <h4 className="text-sm font-medium">Personal DM Agent</h4>
              <p className="text-xs text-muted-foreground mt-1">
                Override the agent used in your personal DM with the bot. Defaults to the workspace
                default.
              </p>
            </div>
          </div>
        </div>
        <div className="p-4 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 items-end">
            <div>
              <Label className="text-xs font-medium mb-1.5">Agent</Label>
              <Select
                value={dmTemplateId}
                onValueChange={(id) => {
                  setDmTemplateId(id);
                  setDmVersionMode('live');
                  setDmVersionId(undefined);
                }}
              >
                <SelectTrigger className="h-9">
                  <SelectValue placeholder="Select agent" />
                </SelectTrigger>
                <SelectContent>
                  <ScrollArea className="h-[200px]">
                    {defaultAgentTemplates.map((a) => (
                      <SelectItem key={a.id} value={a.id}>
                        {a.name}
                      </SelectItem>
                    ))}
                  </ScrollArea>
                </SelectContent>
              </Select>
            </div>

            <div>
              <Label className="text-xs font-medium mb-1.5">Version</Label>
              <Select
                value={dmVersionMode === 'live' ? '__live__' : dmVersionId || ''}
                onValueChange={(val) => {
                  if (val === '__live__') {
                    setDmVersionMode('live');
                    setDmVersionId(undefined);
                  } else {
                    setDmVersionMode('version');
                    setDmVersionId(val);
                  }
                }}
                disabled={!dmTemplateId}
              >
                <SelectTrigger className="h-9">
                  <SelectValue placeholder="Select version" />
                </SelectTrigger>
                <SelectContent>
                  <ScrollArea className="h-[200px]">
                    <SelectItem value="__live__">Follow live version</SelectItem>
                    {dmVersions.map((v) => (
                      <SelectItem key={v.id} value={v.id}>
                        {v.version == null ? 'Draft' : `Version ${v.version}`}
                        {v.is_live ? ' (live)' : ''}
                      </SelectItem>
                    ))}
                  </ScrollArea>
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="flex items-center justify-end gap-3 pt-2">
            <Button
              variant="outline"
              onClick={handleDeletePersonalDM}
              size="sm"
              className="text-muted-foreground hover:text-foreground"
            >
              Revert to default
            </Button>
            <Button
              onClick={handleSavePersonalDM}
              disabled={!dmTemplateId}
              size="sm"
              className="min-w-[80px]"
            >
              Save
            </Button>
          </div>
        </div>
      </Card>

      {/* Channel Mappings Card */}
      <Card className="overflow-hidden">
        <div className="bg-muted/30 p-4 border-b">
          <div className="flex items-center justify-between">
            <div>
              <h4 className="text-sm font-medium">Channel Mappings</h4>
              <p className="text-xs text-muted-foreground mt-1">
                Assign specific agents to individual channels
              </p>
            </div>
            <div className="flex items-center gap-2">
              <Input
                placeholder="Search channels..."
                value={channelQuery}
                onChange={(e) => setChannelQuery(e.target.value)}
                className="h-8 w-[250px]"
              />
              <Button
                variant="outline"
                size="sm"
                onClick={refreshChannels}
                disabled={channelsLoading}
              >
                {channelsLoading ? 'Loading...' : 'Refresh'}
              </Button>
            </div>
          </div>
        </div>

        <div className="divide-y">
          {/* Add new mapping row */}
          <div className="p-4 bg-muted/20">
            <AddChannelMapping
              channels={channels}
              agents={defaultAgentTemplates}
              onAdd={async (channelId, templateId, versionMode, versionId) => {
                if (!accessToken) return;
                const channel = channels.find((c) => c.id === channelId);
                await upsertSlackChannelRoute(accessToken, {
                  channel_id: channelId,
                  channel_name: channel?.name,
                  agent_template_id: templateId,
                  agent_id: versionMode === 'version' ? versionId : undefined,
                });
                await refreshRoutes();
              }}
            />
          </div>

          {/* Existing mappings */}
          {routes?.channel_routes?.length ? (
            routes.channel_routes.map((r) => <ChannelRow key={r.id} route={r} />)
          ) : (
            <div className="p-8 text-center text-sm text-muted-foreground">
              No channel mappings configured yet
            </div>
          )}
        </div>
      </Card>
    </div>
  );
};

const AddChannelMapping = ({
  channels,
  agents,
  onAdd,
}: {
  channels: SlackChannelsResponse['channels'];
  agents: AgentTemplate[];
  onAdd: (
    channelId: string,
    templateId: string,
    versionMode: 'live' | 'version',
    versionId?: string,
  ) => Promise<void>;
}) => {
  const [selectedChannelId, setSelectedChannelId] = useState<string>('');
  const [selectedTemplateId, setSelectedTemplateId] = useState<string>('');
  const [versionMode, setVersionMode] = useState<'live' | 'version'>('live');
  const [selectedVersionId, setSelectedVersionId] = useState<string | undefined>(undefined);
  const [isAdding, setIsAdding] = useState(false);

  const { data: versionsData } = useTemplateVersions(selectedTemplateId || undefined, 1);
  const versions = useMemo(() => versionsData?.agents || [], [versionsData]);

  async function handleAdd() {
    if (!selectedChannelId || !selectedTemplateId) return;
    setIsAdding(true);
    await onAdd(selectedChannelId, selectedTemplateId, versionMode, selectedVersionId);
    setSelectedChannelId('');
    setSelectedTemplateId('');
    setVersionMode('live');
    setSelectedVersionId(undefined);
    setIsAdding(false);
  }

  return (
    <div className="flex items-center gap-3">
      <Select value={selectedChannelId} onValueChange={setSelectedChannelId}>
        <SelectTrigger className="h-9 flex-1">
          <SelectValue placeholder="Select a channel" />
        </SelectTrigger>
        <SelectContent>
          <ScrollArea className="h-[200px]">
            {channels.map((ch) => (
              <SelectItem key={ch.id} value={ch.id}>
                #{ch.name}
              </SelectItem>
            ))}
          </ScrollArea>
        </SelectContent>
      </Select>

      <Select
        value={selectedTemplateId}
        onValueChange={(id) => {
          setSelectedTemplateId(id);
          setVersionMode('live');
          setSelectedVersionId(undefined);
        }}
      >
        <SelectTrigger className="h-9 flex-1">
          <SelectValue placeholder="Select agent" />
        </SelectTrigger>
        <SelectContent>
          <ScrollArea className="h-[200px]">
            {agents.map((a) => (
              <SelectItem key={a.id} value={a.id}>
                {a.name}
              </SelectItem>
            ))}
          </ScrollArea>
        </SelectContent>
      </Select>

      <Select
        value={versionMode === 'live' ? '__live__' : selectedVersionId || ''}
        onValueChange={(val) => {
          if (val === '__live__') {
            setVersionMode('live');
            setSelectedVersionId(undefined);
          } else {
            setVersionMode('version');
            setSelectedVersionId(val);
          }
        }}
        disabled={!selectedTemplateId}
      >
        <SelectTrigger className="h-9 flex-1">
          <SelectValue placeholder="Select version" />
        </SelectTrigger>
        <SelectContent>
          <ScrollArea className="h-[200px]">
            <SelectItem value="__live__">Follow live version</SelectItem>
            {versions.map((v) => (
              <SelectItem key={v.id} value={v.id}>
                {v.version == null ? 'Draft' : `Version ${v.version}`}
                {v.is_live ? ' (live)' : ''}
              </SelectItem>
            ))}
          </ScrollArea>
        </SelectContent>
      </Select>

      <Button
        size="sm"
        onClick={handleAdd}
        disabled={!selectedChannelId || !selectedTemplateId || isAdding}
      >
        <Plus className="h-4 w-4 mr-1" />
        Add
      </Button>
    </div>
  );
};
