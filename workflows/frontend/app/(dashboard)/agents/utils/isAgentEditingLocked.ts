import { UserClass } from '@propelauth/react';
import { Agent } from '../types';

export const isAgentEditingLocked = (agent: Agent, userClass: UserClass) =>
  agent?.user_logs?.last_locked_by_id !== userClass.userId && agent?.agent_template.live_agent_id;
