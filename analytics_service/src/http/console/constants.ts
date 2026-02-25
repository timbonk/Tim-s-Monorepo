export const AUTH_EXEMPT_PATHS = new Set([
  '/health',
  '/api/test/postgres/analytics',
  '/api/test/postgres/primary',
  '/api/test/clickhouse',
]);

export const CORS_ORIGINS: Record<string, string[] | true> = {
  local: true,
  dev: ['https://console.gigaml.net'],
  prod: ['https://console.gigaml.com', 'https://console.giga.ai'],
};
