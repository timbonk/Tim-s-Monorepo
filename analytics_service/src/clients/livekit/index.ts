import { SipClient, AccessToken, RoomAgentDispatch, RoomConfiguration } from 'livekit-server-sdk';
import { SIPTransport } from '@livekit/protocol';
import type {
  AccessTokenOptions,
  CreateSipInboundTrunkOptions,
  CreateSipOutboundTrunkOptions,
  SIPInboundTrunkInfo,
  SIPOutboundTrunkInfo,
  SipOutboundTrunkUpdateOptions,
  VideoGrant,
} from 'livekit-server-sdk';
import * as VaultClient from 'src/clients/vault/index.js';
import { logger } from 'src/logger.js';

// The SDK's SipOutboundTrunkUpdateOptions is missing `address` and `transport`
// that exist on the underlying protobuf SIPOutboundTrunkUpdate message.
// The Python SDK supports these fields, and the Node SDK passes the object
// straight through to the protobuf constructor at runtime.
// TODO: Remove this override when livekit-server-sdk adds the missing fields.
interface SipOutboundTrunkUpdateFieldsIface extends SipOutboundTrunkUpdateOptions {
  address?: string;
  transport?: SIPTransport;
}

// -- Interfaces --

interface CreateInboundTrunkArgsIface extends CreateSipInboundTrunkOptions {
  name: string;
  numbers: string[];
}

// SDK requires transport; we default to AUTO so callers can omit it.
interface CreateOutboundTrunkArgsIface extends Omit<CreateSipOutboundTrunkOptions, 'transport'> {
  name: string;
  address: string;
  numbers: string[];
  transport?: SIPTransport;
}

interface CreateParticipantTokenArgsIface {
  identity: string;
  roomName: string;
  metadata?: string;
  agentName?: string;
  ttl?: string;
}

interface TrunkPairIface {
  inboundTrunkId: string;
  outboundTrunkId: string;
}

// -- Helpers --

interface CredentialsIface {
  apiKey: string;
  apiSecret: string;
  url: string;
}

const getCredentials = async (): Promise<CredentialsIface> => {
  const secrets = await VaultClient.getSecrets([
    'LIVEKIT_API_KEY',
    'LIVEKIT_API_SECRET',
    'LIVEKIT_URL',
  ]);
  return {
    apiKey: secrets.LIVEKIT_API_KEY,
    apiSecret: secrets.LIVEKIT_API_SECRET,
    url: secrets.LIVEKIT_URL,
  };
};

let sipClient: SipClient | null = null;

const getSipClient = async (): Promise<SipClient> => {
  if (sipClient == null) {
    const { apiKey, apiSecret, url } = await getCredentials();
    sipClient = new SipClient(url, apiKey, apiSecret);
  }
  return sipClient;
};

// -- SIP Trunk Operations --

export const createInboundTrunk = async (
  args: CreateInboundTrunkArgsIface,
): Promise<SIPInboundTrunkInfo> => {
  const client = await getSipClient();
  const { name, numbers, ...sdkOpts } = args;

  logger.info({ name, numbers }, 'creating LiveKit inbound SIP trunk');
  const trunk = await client.createSipInboundTrunk(name, numbers, sdkOpts);

  logger.info({ trunkId: trunk.sipTrunkId, name }, 'created LiveKit inbound SIP trunk');
  return trunk;
};

export const createOutboundTrunk = async (
  args: CreateOutboundTrunkArgsIface,
): Promise<SIPOutboundTrunkInfo> => {
  const client = await getSipClient();
  const { name, address, numbers, ...sdkOpts } = args;

  logger.info({ name, address, numbers }, 'creating LiveKit outbound SIP trunk');
  const trunk = await client.createSipOutboundTrunk(name, address, numbers, {
    ...sdkOpts,
    transport: sdkOpts.transport ?? SIPTransport.SIP_TRANSPORT_AUTO,
  });

  logger.info({ trunkId: trunk.sipTrunkId, name }, 'created LiveKit outbound SIP trunk');
  return trunk;
};

export const deleteTrunk = async (trunkId: string): Promise<void> => {
  const client = await getSipClient();

  logger.info({ trunkId }, 'deleting LiveKit SIP trunk');
  await client.deleteSipTrunk(trunkId);
  logger.info({ trunkId }, 'deleted LiveKit SIP trunk');
};

export const getOutboundTrunk = async (trunkId: string): Promise<SIPOutboundTrunkInfo | null> => {
  const client = await getSipClient();

  logger.info({ trunkId }, 'fetching LiveKit outbound SIP trunk');
  const trunks = await client.listSipOutboundTrunk({ trunkIds: [trunkId] });
  const trunk = trunks[0] ?? null;

  if (trunk == null) {
    logger.info({ trunkId }, 'LiveKit outbound SIP trunk not found');
  }

  return trunk;
};

export const updateOutboundTrunkAddress = async (
  trunkId: string,
  address: string,
): Promise<SIPOutboundTrunkInfo> => {
  const client = await getSipClient();

  logger.info({ trunkId, address }, 'updating LiveKit outbound SIP trunk address');

  const fields: SipOutboundTrunkUpdateFieldsIface = { address };
  const updated = await client.updateSipOutboundTrunkFields(trunkId, fields);

  logger.info({ trunkId, address }, 'updated LiveKit outbound SIP trunk address');
  return updated;
};

// -- Token Generation --

export const createParticipantToken = async (
  args: CreateParticipantTokenArgsIface,
): Promise<string> => {
  const { apiKey, apiSecret } = await getCredentials();

  const tokenOpts: AccessTokenOptions = { identity: args.identity };
  if (args.ttl != null) tokenOpts.ttl = args.ttl;
  if (args.metadata != null) tokenOpts.metadata = args.metadata;

  const token = new AccessToken(apiKey, apiSecret, tokenOpts);

  const grant: VideoGrant = {
    roomJoin: true,
    room: args.roomName,
    canPublish: true,
    canPublishData: true,
    canSubscribe: true,
  };
  token.addGrant(grant);

  if (args.agentName != null) {
    token.roomConfig = new RoomConfiguration({
      agents: [new RoomAgentDispatch({ agentName: args.agentName })],
    });
  }

  const jwt = await token.toJwt();

  logger.info(
    { identity: args.identity, roomName: args.roomName, hasAgent: args.agentName != null },
    'created LiveKit participant token',
  );
  return jwt;
};

// -- Type Re-exports --

export type {
  CreateInboundTrunkArgsIface,
  CreateOutboundTrunkArgsIface,
  CreateParticipantTokenArgsIface,
  TrunkPairIface,
};
