export enum Environment {
  Local = 'local',
  Dev = 'dev',
  Prod = 'prod',
}

const ENV_LOOKUP: Record<string, Environment | undefined> = {
  local: Environment.Local,
  dev: Environment.Dev,
  prod: Environment.Prod,
};

const raw = process.env.ENV ?? 'local';
const resolved = ENV_LOOKUP[raw];

if (resolved == null) {
  throw new Error(`Unknown ENV="${raw}", expected one of: ${Object.keys(ENV_LOOKUP).join(', ')}`);
}

export const ENVIRONMENT: Environment = resolved;
