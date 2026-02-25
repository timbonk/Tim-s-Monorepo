import type { AuthUserIface } from 'src/http/middleware/auth.js';
import { queryGetSecretById, serializeSecret } from './shared.js';
import type { SecretResponseIface } from './shared.js';

interface GetSecretArgsIface {
  secretId: string;
  user: AuthUserIface;
}

export const getSecret = async (args: GetSecretArgsIface): Promise<SecretResponseIface> => {
  const row = await queryGetSecretById({
    secretId: args.secretId,
    teamId: args.user.teamId,
    orgId: args.user.orgId,
  });
  if (row == null) {
    throw new Error('Secret not found');
  }
  return serializeSecret(row);
};
