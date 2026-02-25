import { WebClient } from '@slack/web-api';
import type {
  AuthTestResponse,
  ChatPostMessageResponse,
  ConversationsListResponse,
  ConversationsOpenResponse,
  OauthV2AccessResponse,
  UsersLookupByEmailResponse,
} from '@slack/web-api';
import * as VaultClient from 'src/clients/vault/index.js';

const TIMEOUT_MS = 10_000;

const web = new WebClient(undefined, { timeout: TIMEOUT_MS });

// -- Exported functions --

export const oauthAccess = async (code: string): Promise<OauthV2AccessResponse> => {
  const secrets = await VaultClient.getSecrets([
    'SLACK_CLIENT_ID',
    'SLACK_CLIENT_SECRET',
    'SLACK_REDIRECT_URI',
  ] as const);

  return web.oauth.v2.access({
    client_id: secrets.SLACK_CLIENT_ID,
    client_secret: secrets.SLACK_CLIENT_SECRET,
    code,
    redirect_uri: secrets.SLACK_REDIRECT_URI,
  });
};

export const authTest = async (botToken: string): Promise<AuthTestResponse> => {
  return web.auth.test({ token: botToken });
};

export const usersLookupByEmail = async (
  botToken: string,
  email: string,
): Promise<UsersLookupByEmailResponse> => {
  return web.users.lookupByEmail({ token: botToken, email });
};

export const conversationsOpen = async (
  botToken: string,
  users: string,
): Promise<ConversationsOpenResponse> => {
  return web.conversations.open({ token: botToken, users });
};

interface ConversationsListOptsIface {
  types?: string;
  limit?: number;
  cursor?: string;
}

export const conversationsList = async (
  botToken: string,
  opts: ConversationsListOptsIface,
): Promise<ConversationsListResponse> => {
  return web.conversations.list({ token: botToken, ...opts });
};

interface ChatPostMessageOptsIface {
  channel: string;
  text: string;
  thread_ts?: string;
}

export const chatPostMessage = async (
  botToken: string,
  opts: ChatPostMessageOptsIface,
): Promise<ChatPostMessageResponse> => {
  return web.chat.postMessage({ token: botToken, ...opts });
};
