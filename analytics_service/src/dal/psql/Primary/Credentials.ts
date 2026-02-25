// Enums

export enum SecretStatus {
  Active = 'active',
  Disabled = 'disabled',
}

export enum AuditEventType {
  Created = 'created',
  Rotated = 'rotated',
  Disabled = 'disabled',
  Enabled = 'enabled',
}

// Row interfaces (credentials_teamsecret)

export interface TeamSecretIface {
  id: string;
  team_id: string;
  org_id: string;
  name: string;
  description: string;
  aws_secret_arn: string;
  status: SecretStatus;
  value_hint: string;
  created_by_id: string;
  created_by_name: string;
  created_at: Date;
  updated_at: Date;
}

// Row interfaces (credentials_secretauditlog)

export interface SecretAuditLogIface {
  id: string;
  secret_id: string;
  event_type: AuditEventType;
  performed_by_id: string;
  performed_by_name: string;
  metadata: Record<string, unknown>;
  created_at: Date;
}
