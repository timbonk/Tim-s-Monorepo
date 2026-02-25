import { randomUUID } from 'node:crypto';
import { uuidv7 } from 'uuidv7';
import * as PostgresClient from 'src/clients/postgres/index.js';
import type { ScopedClientIface } from 'src/clients/postgres/iface/index.js';
import * as dalPsql from 'src/dal/psql/index.js';

// Helpers

export const generateValueHint = (value: string): string => {
  if (value.length < 6) return '';
  if (value.length < 12) return `...${value.slice(-2)}`;
  return `...${value.slice(-4)}`;
};

export const generateSecretId = (): string => `secret_${randomUUID()}`;

// Response interfaces

export interface SecretResponseIface {
  id: string;
  name: string;
  description: string;
  status: string;
  valueHint: string;
  teamId: string;
  createdById: string;
  createdByName: string;
  createdAt: Date;
  updatedAt: Date;
}

export interface AuditLogResponseIface {
  id: string;
  eventType: string;
  performedById: string;
  performedByName: string;
  metadata: Record<string, unknown>;
  createdAt: Date;
}

// Serialization

export const serializeSecret = (
  row: dalPsql.Primary.Credentials.TeamSecretIface,
): SecretResponseIface => ({
  id: row.id,
  name: row.name,
  description: row.description,
  status: row.status,
  valueHint: row.value_hint,
  teamId: row.team_id,
  createdById: row.created_by_id,
  createdByName: row.created_by_name,
  createdAt: row.created_at,
  updatedAt: row.updated_at,
});

export const serializeAuditLog = (
  row: dalPsql.Primary.Credentials.SecretAuditLogIface,
): AuditLogResponseIface => ({
  id: row.id,
  eventType: row.event_type,
  performedById: row.performed_by_id,
  performedByName: row.performed_by_name,
  metadata: row.metadata,
  createdAt: row.created_at,
});

// Shared query helpers

interface GetSecretByIdArgsIface {
  secretId: string;
  teamId: string;
  orgId: string;
}

export const queryGetSecretById = async (
  args: GetSecretByIdArgsIface,
): Promise<dalPsql.Primary.Credentials.TeamSecretIface | null> => {
  const result = await PostgresClient.Primary.query<dalPsql.Primary.Credentials.TeamSecretIface>(
    `SELECT *
     FROM credentials_teamsecret
     WHERE id = $1 AND team_id = $2 AND org_id = $3`,
    [args.secretId, args.teamId, args.orgId],
  );
  return result.rows[0] ?? null;
};

export const queryUpdateSecretStatus = async (
  query: ScopedClientIface['query'],
  secretId: string,
  status: string,
): Promise<dalPsql.Primary.Credentials.TeamSecretIface> => {
  const result = await query<dalPsql.Primary.Credentials.TeamSecretIface>(
    `UPDATE credentials_teamsecret
     SET status = $1, updated_at = NOW()
     WHERE id = $2
     RETURNING *`,
    [status, secretId],
  );
  if (result.rows[0] == null) {
    throw new Error(`Secret ${secretId} not found during status update`);
  }
  return result.rows[0];
};

export interface InsertAuditLogArgsIface {
  secretId: string;
  eventType: string;
  performedById: string;
  performedByName: string;
  metadata: Record<string, unknown>;
}

export const queryInsertAuditLog = async (
  query: ScopedClientIface['query'],
  args: InsertAuditLogArgsIface,
): Promise<dalPsql.Primary.Credentials.SecretAuditLogIface> => {
  const result = await query<dalPsql.Primary.Credentials.SecretAuditLogIface>(
    `INSERT INTO credentials_secretauditlog
       (id, secret_id, event_type, performed_by_id, performed_by_name, metadata, created_at)
     VALUES ($1, $2, $3, $4, $5, $6, NOW())
     RETURNING *`,
    [
      uuidv7(),
      args.secretId,
      args.eventType,
      args.performedById,
      args.performedByName,
      JSON.stringify(args.metadata),
    ],
  );
  if (result.rows[0] == null) {
    throw new Error(`Failed to insert audit log for secret ${args.secretId}`);
  }
  return result.rows[0];
};
