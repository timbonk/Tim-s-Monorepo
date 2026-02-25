import { AuthRole } from '@/types/auth';
import type { Ticket } from '../types';

// Organization-specific API restrictions
export const ORG_API_RESTRICTIONS: Record<string, string[]> = {
  'b9e7b5e3-33da-4b9f-9c08-a68e7c801ba0': [
    // Rio organization
    'create_reservation',
  ],
};

interface UserClass {
  isRole: (orgId: string, role: AuthRole) => boolean;
  isAtLeastRole: (orgId: string, role: AuthRole) => boolean;
}

interface ActiveOrg {
  orgId?: string;
}

export const filterTicketsByRole = (
  tickets: Ticket[],
  userClass: UserClass | null | undefined,
  activeOrg: ActiveOrg | null | undefined,
): Ticket[] => {
  if (!userClass || !activeOrg?.orgId) {
    return tickets;
  }

  const restrictedApis = ORG_API_RESTRICTIONS[activeOrg.orgId];
  if (!restrictedApis) {
    return tickets;
  }

  const isMember = userClass.isRole(activeOrg.orgId, AuthRole.MEMBER);
  const isHigherRole = userClass.isAtLeastRole(activeOrg.orgId, AuthRole.ADMIN);
  const shouldFilter = isMember && !isHigherRole;

  if (!shouldFilter) {
    return tickets;
  }

  return tickets.filter((ticket) => {
    if ('messages' in ticket && Array.isArray(ticket.messages)) {
      const toolMessages = ticket.messages.filter((msg) => 'role' in msg && msg.role === 'tool');
      const hasRestrictedApi = toolMessages.some((msg) => {
        const logs = 'logs' in msg ? (msg.logs as Record<string, unknown> | undefined) : undefined;
        if (logs?.name && typeof logs.name === 'string') {
          return restrictedApis.includes(logs.name);
        }
        return false;
      });
      return !hasRestrictedApi;
    }
    return true;
  });
};
