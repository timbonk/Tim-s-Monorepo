import { initBaseAuth } from '@propelauth/node';
import type {
  ApiKeyValidation,
  UserClass,
  UserMetadata,
  UsersInOrgPagedResponse,
  UsersInOrgQuery,
} from '@propelauth/node';
import type { Organization } from '@propelauth/node-apis';
import * as VaultClient from 'src/clients/vault/index.js';

export type {
  ApiKeyValidation,
  UserClass,
  UserMetadata,
  UsersInOrgPagedResponse,
  UsersInOrgQuery,
} from '@propelauth/node';
export type { Organization } from '@propelauth/node-apis';

type PropelAuthIface = ReturnType<typeof initBaseAuth>;

let instance: PropelAuthIface | null = null;

const getInstance = async (): Promise<PropelAuthIface> => {
  if (instance != null) return instance;
  const secrets = await VaultClient.getSecrets(['AUTH_URL', 'AUTH_API_KEY'] as const);
  instance = initBaseAuth({ authUrl: secrets.AUTH_URL, apiKey: secrets.AUTH_API_KEY });
  return instance;
};

/**
 * Validates an access token from the Authorization header and returns a UserClass
 * with helper methods for org/role lookups.
 */
export const validateAccessTokenAndGetUserClass = async (
  authorizationHeader: string,
): Promise<UserClass> => {
  const auth = await getInstance();
  return auth.validateAccessTokenAndGetUserClass(authorizationHeader);
};

/**
 * Validates an API key token and returns its associated metadata, user, and org.
 *
 * Equivalent to Django's `auth.validate_api_key(authorization)`.
 */
export const validateApiKey = async (apiKeyToken: string): Promise<ApiKeyValidation> => {
  const auth = await getInstance();
  return auth.validateApiKey(apiKeyToken);
};

/**
 * Fetches a paginated list of users belonging to an organization.
 *
 * Equivalent to Django's `auth.fetch_users_in_org(org_id, include_orgs, page_size, page_number)`.
 */
export const fetchUsersInOrg = async (query: UsersInOrgQuery): Promise<UsersInOrgPagedResponse> => {
  const auth = await getInstance();
  return auth.fetchUsersInOrg(query);
};

interface FetchUserMetadataByUserIdArgsIface {
  userId: string;
  includeOrgs?: boolean;
}

/**
 * Fetches user metadata by user ID. Returns null if the user is not found.
 */
export const fetchUserMetadataByUserId = async (
  args: FetchUserMetadataByUserIdArgsIface,
): Promise<UserMetadata | null> => {
  const auth = await getInstance();
  return auth.fetchUserMetadataByUserId(args.userId, args.includeOrgs);
};

interface FetchUserMetadataByEmailArgsIface {
  email: string;
  includeOrgs?: boolean;
}

/**
 * Fetches user metadata by email. Returns null if the user is not found.
 */
export const fetchUserMetadataByEmail = async (
  args: FetchUserMetadataByEmailArgsIface,
): Promise<UserMetadata | null> => {
  const auth = await getInstance();
  return auth.fetchUserMetadataByEmail(args.email, args.includeOrgs);
};

/**
 * Fetches organization details by org ID. Returns null if the org is not found.
 */
export const fetchOrg = async (orgId: string): Promise<Organization | null> => {
  const auth = await getInstance();
  return auth.fetchOrg(orgId);
};
