/**
 * Types for team-scoped secrets management (ENG-4761)
 */

export interface Secret {
  id: string;
  name: string;
  description: string;
  status: 'active' | 'disabled';
  value_hint: string; // e.g., "...x7Kf" - last 4 chars only
  team_id: string;
  team_name: string;
  created_by_id: string;
  created_by_name: string;
  created_at: number; // epoch milliseconds
  updated_at: number; // epoch milliseconds
}

export interface SecretAuditLog {
  id: string;
  event_type: 'created' | 'rotated' | 'disabled' | 'enabled';
  performed_by_id: string;
  performed_by_name: string;
  metadata: {
    ip_address?: string;
    user_agent?: string;
    [key: string]: unknown;
  };
  created_at: number; // epoch milliseconds
}

export interface CreateSecretParams {
  name: string;
  value: string;
  description?: string;
}

export interface RotateSecretParams {
  value: string;
}

export interface SecretsListResponse {
  secrets: Secret[];
}

export interface SecretResponse {
  secret: Secret;
}

export interface AuditLogsResponse {
  audit_logs: SecretAuditLog[];
}
