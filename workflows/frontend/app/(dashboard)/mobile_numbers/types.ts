//providers (support telnyx and twilio for now)
export enum Providers {
  TWILIO = 'twilio',
  TELNYX = 'telnyx',
}

export enum CountryCodes {
  US = 'US',
  CA = 'CA',
  UK = 'GB',
}

/**
 * Twilio WhatsApp sender status values.
 * Note: We use a union type with `string` fallback to handle unknown statuses
 * from Twilio without breaking.
 */
export type WhatsAppSenderStatus =
  | 'CREATING'
  | 'ONLINE'
  | 'OFFLINE'
  | 'PENDING_VERIFICATION'
  | 'VERIFYING'
  | 'ONLINE:UPDATING'
  | 'TWILIO_REVIEW'
  | 'DRAFT'
  | 'STUBBED'
  | (string & {}); // Allow unknown statuses

export const WHATSAPP_SENDER_STATUS = {
  CREATING: 'CREATING',
  ONLINE: 'ONLINE',
  OFFLINE: 'OFFLINE',
  PENDING_VERIFICATION: 'PENDING_VERIFICATION',
  VERIFYING: 'VERIFYING',
  ONLINE_UPDATING: 'ONLINE:UPDATING',
  TWILIO_REVIEW: 'TWILIO_REVIEW',
  DRAFT: 'DRAFT',
  STUBBED: 'STUBBED',
} as const;

export interface WhatsAppSenderStatusResponse {
  status: WhatsAppSenderStatus;
  failed: boolean;
}

export interface MobileNumber {
  id?: string;
  number: string;
  agent_id?: string; // This will be the agent template ID
  agent_version_id?: string; // This will be the specific version ID
  agent_version?: string;
  agent_name?: string;
  provider?: Providers;
  description?: string;
  // Optional per-number default initialization values (server may return this)
  default_initialization_values?: Record<string, any>;
  // WhatsApp sender SID from Twilio - if set, WhatsApp is enabled
  whatsapp_sender_sid?: string;
  // WhatsApp sender status
  whatsapp_sender_status?: WhatsAppSenderStatus;
}

export interface AvailableNumbersResponse {
  numbers: string[];
}
