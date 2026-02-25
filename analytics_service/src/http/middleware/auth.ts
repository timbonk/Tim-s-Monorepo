import type { RequestHandler } from 'express';
import * as PropelAuthClient from 'src/clients/propelauth/index.js';
import { validateTeamMembership } from 'src/clients/giga-support/index.js';
import { ENVIRONMENT, Environment } from 'src/constants/Environment.js';

export enum AuthRole {
  VIEWER = 'Viewer',
  MEMBER = 'Member',
  ADMIN = 'Admin',
  OWNER = 'Owner',
  INTERNAL_OWNER = 'Internal Owner',
}

export interface AuthUserIface {
  userId: string;
  orgId: string;
  email: string;
  orgName: string;
  role: AuthRole;
  teamId: string;
}

declare global {
  namespace Express {
    interface Request {
      user?: AuthUserIface;
    }
  }
}

const INTEGRATION_TEST = process.env.INTEGRATION_TEST === 'true';

/** Validates a service-to-service Bearer token. */
export const requireServiceAuth: RequestHandler = (req, res, next) => {
  if (ENVIRONMENT === Environment.Local) {
    next();
    return;
  }

  const authHeader = req.get('Authorization');
  if (authHeader == null || !authHeader.startsWith('Bearer ')) {
    res.status(401).json({ error: 'Unauthorized' });
    return;
  }

  const token = authHeader.slice('Bearer '.length);
  const expected = process.env.ANALYTICS_TOKEN;

  if (expected != null && token === expected) {
    next();
    return;
  }

  res.status(401).json({ error: 'Unauthorized' });
};

/**
 * Validates a PropelAuth user token and populates req.user.
 *
 * When ENV=local and INTEGRATION_TEST=true, PropelAuth is bypassed and a
 * synthetic user is built from X-Test-* headers. This lets integration tests
 * exercise user-authed routes without a real PropelAuth instance.
 */
export const requireAuth: RequestHandler = async (req, res, next) => {
  const authHeader = req.get('Authorization');
  if (authHeader == null || !authHeader.startsWith('Bearer ')) {
    res.status(401).json({ error: 'Unauthorized' });
    return;
  }

  const teamId = req.get('X-Team-Id');
  if (teamId == null) {
    res.status(400).json({ error: 'X-Team-Id header is required' });
    return;
  }

  if (ENVIRONMENT === Environment.Local && INTEGRATION_TEST) {
    req.user = {
      userId: req.get('X-Test-User-Id') ?? 'test-user',
      orgId: req.get('X-Test-Org-Id') ?? 'test-org',
      email: req.get('X-Test-Email') ?? 'test@test.com',
      orgName: 'Test Org',
      role: AuthRole.OWNER,
      teamId,
    };
    next();
    return;
  }

  try {
    const userClass = await PropelAuthClient.validateAccessTokenAndGetUserClass(authHeader);
    const { activeOrgId } = userClass;
    const org = activeOrgId != null ? userClass.getOrg(activeOrgId) : null;
    if (org == null) {
      res.status(401).json({ error: 'No active organization' });
      return;
    }

    const isMember = await validateTeamMembership({
      userId: userClass.userId,
      orgId: org.orgId,
      teamId,
    });

    if (!isMember) {
      res.status(403).json({ error: 'User does not belong to the specified team' });
      return;
    }

    req.user = {
      userId: userClass.userId,
      orgId: org.orgId,
      email: userClass.email,
      orgName: org.orgName,
      role: org.userAssignedRole as AuthRole,
      teamId,
    };
    next();
  } catch {
    res.status(401).json({ error: 'Unauthorized' });
  }
};
