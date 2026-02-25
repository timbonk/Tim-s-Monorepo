import { z } from 'zod';
import * as VaultClient from 'src/clients/vault/index.js';
import { zendeskFetch } from './fetch.js';

// -- Schemas --

const TokenResponseSchema = z.object({
  access_token: z.string(),
  token_type: z.string(),
  scope: z.string(),
});

const UserSchema = z
  .object({
    id: z.number(),
    email: z.string(),
    name: z.string(),
    role: z.string(),
  })
  .passthrough();

const VerifyTokenResponseSchema = z.object({
  user: UserSchema,
});

// -- Types --

export type TokenResponseIface = z.infer<typeof TokenResponseSchema>;
export type UserIface = z.infer<typeof UserSchema>;

// -- Functions --

export const exchangeCodeForToken = async (
  subdomain: string,
  code: string,
): Promise<TokenResponseIface> => {
  const secrets = await VaultClient.getSecrets([
    'ZENDESK_CLIENT_ID',
    'ZENDESK_CLIENT_SECRET',
    'ZENDESK_REDIRECT_URL',
  ] as const);

  const json = await zendeskFetch({
    subdomain,
    path: '/oauth/tokens',
    method: 'POST',
    body: {
      grant_type: 'authorization_code',
      code,
      client_id: secrets.ZENDESK_CLIENT_ID,
      client_secret: secrets.ZENDESK_CLIENT_SECRET,
      redirect_uri: secrets.ZENDESK_REDIRECT_URL,
      scope: 'read write',
    },
    label: 'Zendesk OAuth token exchange',
  });

  return TokenResponseSchema.parse(json);
};

export const verifyToken = async (subdomain: string, accessToken: string): Promise<UserIface> => {
  const json = await zendeskFetch({
    subdomain,
    accessToken,
    path: '/api/v2/users/me.json',
    label: 'Zendesk verify token',
  });
  const data = VerifyTokenResponseSchema.parse(json);
  return data.user;
};
