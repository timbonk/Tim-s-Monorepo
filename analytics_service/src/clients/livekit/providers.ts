import { createInboundTrunk, createOutboundTrunk, deleteTrunk } from './index.js';
import type { TrunkPairIface } from './index.js';
import { logger } from 'src/logger.js';

// Twilio SIP signaling IPs (used for inbound trunk IP allowlisting)
// https://www.twilio.com/docs/sip-trunking#ip-addresses
const TWILIO_SIGNALING_IPS = [
  '54.172.60.0/30', // North America Virginia
  '54.244.51.0/30', // North America Oregon
  '54.171.127.192/30', // Europe Ireland
  '35.156.191.128/30', // Europe Frankfurt
  '54.65.63.192/30', // Asia-Pacific Tokyo
  '54.169.127.128/30', // Asia-Pacific Singapore
  '54.252.254.64/30', // Asia-Pacific Sydney
  '177.71.206.192/30', // South America São Paulo
];

const DEFAULT_TELNYX_ADDRESS = 'sip.telnyx.com';

interface CreateTelnyxTrunksArgsIface {
  name: string;
  numbers: string[];
  authUsername: string;
  authPassword: string;
  address?: string;
}

interface CreateTwilioTrunksArgsIface {
  name: string;
  numbers: string[];
  authUsername: string;
  authPassword: string;
  address: string;
}

// Clean up any successfully created trunks when one of a pair fails.
const cleanupSettledTrunks = async (
  results: PromiseSettledResult<{ sipTrunkId: string }>[],
): Promise<void> => {
  for (const result of results) {
    if (result.status === 'fulfilled') {
      try {
        await deleteTrunk(result.value.sipTrunkId);
      } catch (err) {
        logger.error(
          { err, trunkId: result.value.sipTrunkId },
          'failed to clean up orphaned trunk',
        );
      }
    }
  }
};

const getFirstError = (results: PromiseSettledResult<unknown>[]): unknown => {
  for (const result of results) {
    if (result.status === 'rejected') return result.reason;
  }
  return new Error('unknown error');
};

export const createTelnyxTrunks = async (
  args: CreateTelnyxTrunksArgsIface,
): Promise<TrunkPairIface> => {
  // TODO: Add Telnyx signaling IP allowlist to inbound trunk once we find their documented IP ranges.
  const results = await Promise.allSettled([
    createInboundTrunk({ name: args.name, numbers: args.numbers }),
    createOutboundTrunk({
      name: args.name,
      address: args.address ?? DEFAULT_TELNYX_ADDRESS,
      numbers: args.numbers,
      authUsername: args.authUsername,
      authPassword: args.authPassword,
    }),
  ]);

  const [inboundResult, outboundResult] = results;
  if (inboundResult.status === 'rejected' || outboundResult.status === 'rejected') {
    await cleanupSettledTrunks(results);
    throw getFirstError(results);
  }

  return {
    inboundTrunkId: inboundResult.value.sipTrunkId,
    outboundTrunkId: outboundResult.value.sipTrunkId,
  };
};

export const createTwilioTrunks = async (
  args: CreateTwilioTrunksArgsIface,
): Promise<TrunkPairIface> => {
  const results = await Promise.allSettled([
    createInboundTrunk({
      name: args.name,
      numbers: args.numbers,
      allowedAddresses: TWILIO_SIGNALING_IPS,
    }),
    createOutboundTrunk({
      name: args.name,
      address: args.address,
      numbers: args.numbers,
      authUsername: args.authUsername,
      authPassword: args.authPassword,
    }),
  ]);

  const [inboundResult, outboundResult] = results;
  if (inboundResult.status === 'rejected' || outboundResult.status === 'rejected') {
    await cleanupSettledTrunks(results);
    throw getFirstError(results);
  }

  return {
    inboundTrunkId: inboundResult.value.sipTrunkId,
    outboundTrunkId: outboundResult.value.sipTrunkId,
  };
};
