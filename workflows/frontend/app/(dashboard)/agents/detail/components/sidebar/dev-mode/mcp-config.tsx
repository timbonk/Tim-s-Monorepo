'use client';

import { useAtom, useAtomValue } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { TextContainer } from '@/components/containers/TextContainer';
import { Body, BodySmall, Heading5 } from '@/components/typography/brand';
import { SwitchText } from '@/components/ui/switch-text';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Plus, Trash2, Save } from 'lucide-react';
import { useMemo, useState, useEffect } from 'react';
import { MCPConfig, MCPServerConfig } from '@/app/(dashboard)/agents/types';
import { useAuthInfo } from '@propelauth/react';
import { activeOrgTokenAtom } from '@/jotai/auth';
import useGetFullName from '@/hooks/auth/useGetFullName';
import { updateAgent } from '@/app/(dashboard)/agents/actions';
import { toast } from 'sonner';

const MCPConfigPanel = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const fullName = useGetFullName();
  const { userClass } = useAuthInfo();

  const initial: MCPConfig = useMemo(() => {
    return (
      selectedAgent?.mcp_config ?? {
        enabled: false,
        namespace_prefix: 'mcp',
        servers: [],
      }
    );
  }, [selectedAgent]);

  const [localCfg, setLocalCfg] = useState<MCPConfig>(initial);
  // Track a snapshot of the last saved config to detect changes
  const [savedCfg, setSavedCfg] = useState<MCPConfig>(initial);
  // Local UI state for args input per server index, so users can type invalid JSON without losing input
  const [argsInputValues, setArgsInputValues] = useState<Record<number, string>>({});
  const [argsErrors, setArgsErrors] = useState<Record<number, string | null>>({});
  const [isSaving, setIsSaving] = useState(false);

  // Keep local config in sync when selectedAgent changes
  useEffect(() => {
    // Sync local state and saved snapshot to the newly selected agent's config
    setLocalCfg(initial);
    setSavedCfg(initial);
    // Initialize args inputs from current servers
    const inputs: Record<number, string> = {};
    const errors: Record<number, string | null> = {};
    (initial.servers || []).forEach((srv, idx) => {
      inputs[idx] = JSON.stringify(srv.args || [], null, 2);
      errors[idx] = null;
    });
    setArgsInputValues(inputs);
    setArgsErrors(errors);
  }, [initial]);

  // When servers list length changes (add/remove), initialize inputs for new indices
  useEffect(() => {
    const inputs: Record<number, string> = {};
    const errors: Record<number, string | null> = {};
    (localCfg.servers || []).forEach((srv, idx) => {
      inputs[idx] = argsInputValues[idx] ?? JSON.stringify(srv.args || [], null, 2);
      errors[idx] = argsErrors[idx] ?? null;
    });
    setArgsInputValues(inputs);
    setArgsErrors(errors);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [localCfg.servers.length]);

  const isDirty = useMemo(
    () => JSON.stringify(localCfg) !== JSON.stringify(savedCfg),
    [localCfg, savedCfg],
  );
  const hasInvalidArgs = useMemo(() => Object.values(argsErrors).some(Boolean), [argsErrors]);

  if (!selectedAgent) return null;

  const setEnabled = (value: boolean) => {
    setLocalCfg((prev) => {
      const next = { ...prev, enabled: value };
      setSelectedAgent((prevAgent) => (prevAgent ? { ...prevAgent, mcp_config: next } : prevAgent));
      return next;
    });
  };

  const updateNamespace = (value: string) => {
    setLocalCfg((prev) => {
      const next = { ...prev, namespace_prefix: value };
      setSelectedAgent((prevAgent) => (prevAgent ? { ...prevAgent, mcp_config: next } : prevAgent));
      return next;
    });
  };

  const addServer = () => {
    const newSrv: MCPServerConfig = {
      id: '',
      script_path: '',
      args: [],
      env: {},
      include_tools: [],
      exclude_tools: [],
    };
    setLocalCfg((prev) => {
      const next = { ...prev, servers: [...prev.servers, newSrv] };
      setSelectedAgent((prevAgent) => (prevAgent ? { ...prevAgent, mcp_config: next } : prevAgent));
      return next;
    });
  };

  const updateServer = (idx: number, patch: Partial<MCPServerConfig>) => {
    setLocalCfg((prev) => {
      const servers = prev.servers.map((s, i) => (i === idx ? { ...s, ...patch } : s));
      const next = { ...prev, servers };
      setSelectedAgent((prevAgent) => (prevAgent ? { ...prevAgent, mcp_config: next } : prevAgent));
      return next;
    });
  };

  const removeServer = (idx: number) => {
    setLocalCfg((prev) => {
      const servers = prev.servers.filter((_, i) => i !== idx);
      const next = { ...prev, servers };
      setSelectedAgent((prevAgent) => (prevAgent ? { ...prevAgent, mcp_config: next } : prevAgent));
      return next;
    });
  };

  const parseList = (value: string): string[] => {
    return value
      .split(',')
      .map((s) => s.trim())
      .filter((s) => s.length > 0);
  };

  const parseEnv = (value: string): Record<string, string> => {
    // Format: KEY=VAL,KEY2=VAL2
    const out: Record<string, string> = {};
    for (const pair of parseList(value)) {
      const [k, ...rest] = pair.split('=');
      if (!k) continue;
      out[k] = rest.join('=');
    }
    return out;
  };

  const envToString = (env: Record<string, string>) =>
    Object.entries(env)
      .map(([k, v]) => `${k}=${v}`)
      .join(', ');

  const handleSave = async () => {
    if (!selectedAgent || !accessToken || !fullName) return;
    setIsSaving(true);
    try {
      const updated = await updateAgent(
        accessToken,
        fullName,
        { ...selectedAgent, mcp_config: localCfg },
        true,
      );
      setSelectedAgent(updated);
      setSavedCfg(localCfg);
      toast.success('MCP configuration saved');
    } catch (e) {
      toast.error('Failed to save MCP configuration');
      console.error(e);
    } finally {
      setIsSaving(false);
    }
  };

  const onArgsChange = (idx: number, value: string) => {
    setArgsInputValues((prev) => ({ ...prev, [idx]: value }));
    // Try to parse JSON array of strings
    try {
      const parsed = JSON.parse(value);
      if (!Array.isArray(parsed) || parsed.some((x) => typeof x !== 'string')) {
        setArgsErrors((prev) => ({
          ...prev,
          [idx]: 'Must be a JSON array of strings',
        }));
        return;
      }
      setArgsErrors((prev) => ({ ...prev, [idx]: null }));
      updateServer(idx, { args: parsed });
    } catch (err) {
      setArgsErrors((prev) => ({ ...prev, [idx]: 'Invalid JSON' }));
    }
  };

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5
        subheader="Connect MCP stdio servers and expose their tools to the agent"
        isBorder={true}
      >
        MCP tools (beta)
      </Heading5>

      <div className="space-y-8">
        <div className="space-y-2">
          <Body>Enable MCP</Body>
          <BodySmall className="text-gray-500 mt-1">
            Enable the Model Context Protocol integration for this agent
          </BodySmall>
          <SwitchText
            id="mcp-enabled"
            checked={!!localCfg.enabled}
            onCheckedChange={setEnabled}
            disabled={!selectedAgent.is_draft}
          />
        </div>

        <div className="space-y-2">
          <Body>Namespace prefix</Body>
          <Input
            value={localCfg.namespace_prefix}
            onChange={(e) => updateNamespace(e.target.value)}
            placeholder="mcp"
            disabled={!selectedAgent.is_draft}
          />
        </div>

        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <Body>Servers</Body>
            <Button variant="secondary" onClick={addServer} disabled={!selectedAgent.is_draft}>
              <Plus className="h-4 w-4 mr-2" /> Add server
            </Button>
          </div>

          {localCfg.servers.length === 0 && (
            <BodySmall className="text-gray-500">No servers configured</BodySmall>
          )}

          {localCfg.servers.map((srv, idx) => (
            <div key={idx} className="rounded-md border p-4 space-y-3">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <BodySmall className="mb-1">Server ID</BodySmall>
                  <Input
                    value={srv.id}
                    onChange={(e) => updateServer(idx, { id: e.target.value })}
                    placeholder="notion"
                    disabled={!selectedAgent.is_draft}
                  />
                </div>
                <div>
                  <BodySmall className="mb-1">Script path (.py or .js)</BodySmall>
                  <Input
                    value={srv.script_path}
                    onChange={(e) =>
                      updateServer(idx, {
                        script_path: e.target.value,
                      })
                    }
                    placeholder="/abs/path/server.py"
                    disabled={!selectedAgent.is_draft}
                  />
                </div>
                <div>
                  <BodySmall className="mb-1">Args (JSON array of strings)</BodySmall>
                  {argsErrors[idx] && (
                    <BodySmall className="mb-1 text-red-500">{argsErrors[idx]}</BodySmall>
                  )}
                  <Textarea
                    rows={4}
                    className={
                      argsErrors[idx] ? 'border-red-500 focus-visible:border-red-500' : undefined
                    }
                    value={argsInputValues[idx] ?? JSON.stringify(srv.args || [], null, 2)}
                    onChange={(e) => onArgsChange(idx, e.target.value)}
                    placeholder='["--flag1", "--flag2=value", "some, tricky, text"]'
                    disabled={!selectedAgent.is_draft}
                  />
                </div>
                <div>
                  <BodySmall className="mb-1">Env (KEY=VAL, comma separated)</BodySmall>
                  <Input
                    value={envToString(srv.env || {})}
                    onChange={(e) =>
                      updateServer(idx, {
                        env: parseEnv(e.target.value),
                      })
                    }
                    placeholder="API_KEY=xxxx, OTHER=val"
                    disabled={!selectedAgent.is_draft}
                  />
                </div>
                <div>
                  <BodySmall className="mb-1">Include tools (comma separated)</BodySmall>
                  <Input
                    value={(srv.include_tools || []).join(', ')}
                    onChange={(e) =>
                      updateServer(idx, {
                        include_tools: parseList(e.target.value),
                      })
                    }
                    placeholder="toolA, toolB"
                    disabled={!selectedAgent.is_draft}
                  />
                </div>
                <div>
                  <BodySmall className="mb-1">Exclude tools (comma separated)</BodySmall>
                  <Input
                    value={(srv.exclude_tools || []).join(', ')}
                    onChange={(e) =>
                      updateServer(idx, {
                        exclude_tools: parseList(e.target.value),
                      })
                    }
                    placeholder="toolC"
                    disabled={!selectedAgent.is_draft}
                  />
                </div>
              </div>
              <div className="flex justify-end">
                <Button
                  variant="destructive"
                  onClick={() => removeServer(idx)}
                  disabled={!selectedAgent.is_draft}
                >
                  <Trash2 className="h-4 w-4 mr-2" /> Remove
                </Button>
              </div>
            </div>
          ))}
        </div>

        <div className="flex justify-end">
          <Button
            onClick={handleSave}
            disabled={!selectedAgent.is_draft || isSaving || hasInvalidArgs || !isDirty}
          >
            <Save className="h-4 w-4 mr-2" /> Save
          </Button>
        </div>
      </div>
    </TextContainer>
  );
};

export default MCPConfigPanel;
