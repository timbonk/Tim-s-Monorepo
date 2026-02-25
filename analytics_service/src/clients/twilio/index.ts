import Twilio from 'twilio';
import type TwilioClient from 'twilio/lib/rest/Twilio.js';
import * as VaultClient from 'src/clients/vault/index.js';
import { logger } from 'src/logger.js';

// -- Arg interfaces --

export interface SubAccountCredsIface {
  accountSid: string;
  authToken: string;
}

export interface CreateServiceArgsIface {
  friendlyName: string;
  useInboundWebhookOnNumber?: boolean;
}

export interface CreateTrunkArgsIface {
  friendlyName: string;
  domainName?: string;
}

export interface CreateOriginationUrlArgsIface {
  friendlyName: string;
  sipUrl: string;
  weight: number;
  priority: number;
  enabled: boolean;
}

export interface SearchPhoneNumbersArgsIface {
  countryCode: string;
  areaCode?: string;
  contains?: string;
  limit?: number;
}

export interface PurchasePhoneNumberArgsIface {
  phoneNumber: string;
  friendlyName?: string;
}

export interface ListPhoneNumbersArgsIface {
  phoneNumber?: string;
  friendlyName?: string;
}

export interface CreateSenderConfigurationIface {
  wabaId?: string;
}

export interface CreateSenderArgsIface {
  senderId: string;
  configuration?: CreateSenderConfigurationIface;
}

export interface CreateSipCredentialArgsIface {
  credentialListSid: string;
  username: string;
  password: string;
}

// -- Parent singleton --

let parentSdk: TwilioClient | null = null;

const getParentSdk = async (): Promise<TwilioClient> => {
  if (parentSdk == null) {
    const secrets = await VaultClient.getSecrets([
      'TWILIO_ACCOUNT_SID',
      'TWILIO_AUTH_TOKEN',
    ] as const);
    parentSdk = Twilio(secrets.TWILIO_ACCOUNT_SID, secrets.TWILIO_AUTH_TOKEN);
  }
  return parentSdk;
};

const getSdk = async (creds?: SubAccountCredsIface): Promise<TwilioClient> => {
  if (creds != null) {
    return Twilio(creds.accountSid, creds.authToken);
  }
  return getParentSdk();
};

const getAccount = async (accountSid?: string) => {
  const sdk = await getParentSdk();
  return accountSid != null ? sdk.api.v2010.accounts(accountSid) : sdk.api.v2010.account;
};

// -- Parent singleton — always parent account --

export const createSubaccount = async (friendlyName: string) => {
  logger.info({ friendlyName }, 'Twilio create subaccount');
  const sdk = await getParentSdk();
  return sdk.api.v2010.accounts.create({ friendlyName });
};

export const searchLocalPhoneNumbers = async (args: SearchPhoneNumbersArgsIface) => {
  logger.info(
    { countryCode: args.countryCode, areaCode: args.areaCode },
    'Twilio search local phone numbers',
  );
  const account = await getAccount();
  return account.availablePhoneNumbers(args.countryCode).local.list({
    ...(args.areaCode != null && { areaCode: Number(args.areaCode) }),
    ...(args.contains != null && { contains: args.contains }),
    ...(args.limit != null && { limit: args.limit }),
  });
};

export const searchMobilePhoneNumbers = async (args: SearchPhoneNumbersArgsIface) => {
  logger.info(
    { countryCode: args.countryCode, areaCode: args.areaCode },
    'Twilio search mobile phone numbers',
  );
  const account = await getAccount();
  return account.availablePhoneNumbers(args.countryCode).mobile.list({
    ...(args.areaCode != null && { areaCode: Number(args.areaCode) }),
    ...(args.contains != null && { contains: args.contains }),
    ...(args.limit != null && { limit: args.limit }),
  });
};

export const transferPhoneNumber = async (phoneNumberSid: string, targetAccountSid: string) => {
  logger.info({ phoneNumberSid, targetAccountSid }, 'Twilio transfer phone number');
  const account = await getAccount();
  return account.incomingPhoneNumbers(phoneNumberSid).update({
    accountSid: targetAccountSid,
  });
};

// -- Parent singleton — optional subaccount targeting --

export const purchasePhoneNumber = async (
  args: PurchasePhoneNumberArgsIface,
  accountSid?: string,
) => {
  logger.info({ phoneNumber: args.phoneNumber, accountSid }, 'Twilio purchase phone number');
  const account = await getAccount(accountSid);
  return account.incomingPhoneNumbers.create({
    phoneNumber: args.phoneNumber,
    ...(args.friendlyName != null && { friendlyName: args.friendlyName }),
  });
};

export const listPhoneNumbers = async (args?: ListPhoneNumbersArgsIface, accountSid?: string) => {
  logger.info({ args, accountSid }, 'Twilio list incoming phone numbers');
  const account = await getAccount(accountSid);
  return account.incomingPhoneNumbers.list({
    ...(args?.phoneNumber != null && { phoneNumber: args.phoneNumber }),
    ...(args?.friendlyName != null && { friendlyName: args.friendlyName }),
  });
};

export const removePhoneNumber = async (
  phoneNumberSid: string,
  accountSid?: string,
): Promise<void> => {
  logger.info({ phoneNumberSid, accountSid }, 'Twilio remove phone number');
  const account = await getAccount(accountSid);
  await account.incomingPhoneNumbers(phoneNumberSid).remove();
};

export const createSipCredentialList = async (friendlyName: string, accountSid?: string) => {
  logger.info({ friendlyName, accountSid }, 'Twilio create SIP credential list');
  const account = await getAccount(accountSid);
  return account.sip.credentialLists.create({ friendlyName });
};

export const createSipCredential = async (
  args: CreateSipCredentialArgsIface,
  accountSid?: string,
) => {
  logger.info(
    { credentialListSid: args.credentialListSid, username: args.username, accountSid },
    'Twilio create SIP credential',
  );
  const account = await getAccount(accountSid);
  return account.sip.credentialLists(args.credentialListSid).credentials.create({
    username: args.username,
    password: args.password,
  });
};

// -- Subdomain APIs — parent singleton by default, optional subaccount creds --

export const createTrunk = async (args: CreateTrunkArgsIface, creds?: SubAccountCredsIface) => {
  logger.info({ friendlyName: args.friendlyName }, 'Twilio create trunk');
  const sdk = await getSdk(creds);
  return sdk.trunking.v1.trunks.create({
    friendlyName: args.friendlyName,
    ...(args.domainName != null && { domainName: args.domainName }),
  });
};

export const createOriginationUrl = async (
  trunkSid: string,
  args: CreateOriginationUrlArgsIface,
  creds?: SubAccountCredsIface,
) => {
  logger.info({ trunkSid, friendlyName: args.friendlyName }, 'Twilio create origination URL');
  const sdk = await getSdk(creds);
  return sdk.trunking.v1.trunks(trunkSid).originationUrls.create({
    friendlyName: args.friendlyName,
    sipUrl: args.sipUrl,
    weight: args.weight,
    priority: args.priority,
    enabled: args.enabled,
  });
};

export const attachCredentialList = async (
  trunkSid: string,
  credentialListSid: string,
  creds?: SubAccountCredsIface,
) => {
  logger.info({ trunkSid, credentialListSid }, 'Twilio attach credential list to trunk');
  const sdk = await getSdk(creds);
  return sdk.trunking.v1.trunks(trunkSid).credentialsLists.create({ credentialListSid });
};

export const listTrunkPhoneNumbers = async (trunkSid: string, creds?: SubAccountCredsIface) => {
  logger.info({ trunkSid }, 'Twilio list trunk phone numbers');
  const sdk = await getSdk(creds);
  return sdk.trunking.v1.trunks(trunkSid).phoneNumbers.list();
};

export const associateTrunkPhoneNumber = async (
  trunkSid: string,
  phoneNumberSid: string,
  creds?: SubAccountCredsIface,
) => {
  logger.info({ trunkSid, phoneNumberSid }, 'Twilio associate phone number to trunk');
  const sdk = await getSdk(creds);
  return sdk.trunking.v1.trunks(trunkSid).phoneNumbers.create({ phoneNumberSid });
};

export const createMessagingService = async (
  args: CreateServiceArgsIface,
  creds?: SubAccountCredsIface,
) => {
  logger.info({ friendlyName: args.friendlyName }, 'Twilio create messaging service');
  const sdk = await getSdk(creds);
  return sdk.messaging.v1.services.create({
    friendlyName: args.friendlyName,
    ...(args.useInboundWebhookOnNumber != null && {
      useInboundWebhookOnNumber: args.useInboundWebhookOnNumber,
    }),
  });
};

export const registerMessagingPhoneNumber = async (
  serviceSid: string,
  phoneNumberSid: string,
  creds?: SubAccountCredsIface,
) => {
  logger.info({ serviceSid, phoneNumberSid }, 'Twilio register phone number to messaging service');
  const sdk = await getSdk(creds);
  return sdk.messaging.v1.services(serviceSid).phoneNumbers.create({ phoneNumberSid });
};

export const listMessagingPhoneNumbers = async (
  serviceSid: string,
  creds?: SubAccountCredsIface,
) => {
  logger.info({ serviceSid }, 'Twilio list messaging service phone numbers');
  const sdk = await getSdk(creds);
  return sdk.messaging.v1.services(serviceSid).phoneNumbers.list();
};

export const createWhatsappSender = async (
  args: CreateSenderArgsIface,
  creds?: SubAccountCredsIface,
) => {
  logger.info({ senderId: args.senderId }, 'Twilio create WhatsApp sender');
  const sdk = await getSdk(creds);
  return sdk.messaging.v2.channelsSenders.create({
    senderId: args.senderId,
    ...(args.configuration != null && { configuration: args.configuration }),
  });
};

export const fetchWhatsappSender = async (senderSid: string, creds?: SubAccountCredsIface) => {
  logger.info({ senderSid }, 'Twilio fetch WhatsApp sender');
  const sdk = await getSdk(creds);
  return sdk.messaging.v2.channelsSenders(senderSid).fetch();
};

export const deleteWhatsappSender = async (
  senderSid: string,
  creds?: SubAccountCredsIface,
): Promise<void> => {
  logger.info({ senderSid }, 'Twilio delete WhatsApp sender');
  const sdk = await getSdk(creds);
  await sdk.messaging.v2.channelsSenders(senderSid).remove();
};
