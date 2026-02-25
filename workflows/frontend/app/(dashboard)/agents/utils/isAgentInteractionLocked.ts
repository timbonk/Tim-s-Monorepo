import { Agent, AgentApprovalStatus, SystemPromptStatus } from '../types';
import { UserClass } from '@propelauth/react';

export const isAgentInteractionLocked = (agent: Agent | null, userClass: UserClass | null) =>
  !agent?.is_draft ||
  agent?.policies?.system_prompt_status === SystemPromptStatus.PROCESSING ||
  Boolean(
    !!agent.user_logs?.last_locked_by_id &&
    agent.user_logs?.last_locked_by_id !== userClass?.userId &&
    agent.agent_template.live_agent_id,
  ) ||
  agent?.approval_info?.status !== AgentApprovalStatus.NONE;
