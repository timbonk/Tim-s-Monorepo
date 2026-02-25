// Helper to replace <branch_name> in preview URLs
const getPreviewUrl = (
  defaultUrl: string | undefined,
  fallback: string,
  previewUrlTemplate?: string,
): string => {
  const vercelEnv = process.env.NEXT_PUBLIC_VERCEL_ENV;
  const gitCommitRef = process.env.NEXT_PUBLIC_VERCEL_GIT_COMMIT_REF;

  const template = previewUrlTemplate;

  if (vercelEnv === 'preview' && template && gitCommitRef) {
    const branchName = gitCommitRef.replace(/\//g, '-');
    const previewUrl = template.replace('<branch_name>', branchName);
    return previewUrl;
  }

  return defaultUrl || fallback;
};

export const API_PREFIX: string = getPreviewUrl(
  process.env.NEXT_PUBLIC_BACKEND_API_URL,
  'http://localhost:8000',
  process.env.NEXT_PUBLIC_BACKEND_PREVIEW, // e.g., "https://<branch_name>.backend-preview.gigaml.net"
);
export const ANALYTICS_PREFIX: string = getPreviewUrl(
  process.env.NEXT_PUBLIC_BACKEND_ANALYTICS_URL,
  'http://localhost:8000',
  process.env.NEXT_PUBLIC_BACKEND_PREVIEW, // Uses same backend preview URL
);
export const ZENDESK_CLIENT_ID: string =
  process.env.NEXT_PUBLIC_ZENDESK_CLIENT_ID || 'zdg-gigamlhelp';
export const ZENDESK_REDIRECT_URI: string =
  process.env.NEXT_PUBLIC_ZENDESK_REDIRECT_URI ||
  'http://localhost:3000/external/zendesk_auth_callback';
export const SLACK_CLIENT_ID: string =
  process.env.NEXT_PUBLIC_SLACK_CLIENT_ID || '5748017234246.9190451016372';
export const SLACK_REDIRECT_URI: string =
  process.env.NEXT_PUBLIC_SLACK_REDIRECT_URI ||
  'https://5b962f5a827d.ngrok.app/external/slack_auth_callback';
export const SLACK_SCOPE: string =
  process.env.NEXT_PUBLIC_SLACK_SCOPE ||
  'app_mentions:read,channels:read,chat:write,files:read,files:write,im:history,im:read,im:write,links:read,links:write,reactions:read,reactions:write,users:read,groups:read,groups:history,mpim:read';
export const POSTHOG_API_KEY: string =
  process.env.NEXT_PUBLIC_POSTHOG_API_KEY || 'phc_RX3lcAd3Jq0ugFs1tOaCDyFThNxBEExliib5L6IwwQe';
export const POSTHOG_API_HOST: string =
  process.env.NEXT_PUBLIC_POSTHOG_API_HOST || 'https://app.posthog.com';
export const AGENTS_WEBSOCKET_URL: string = getPreviewUrl(
  process.env.NEXT_PUBLIC_AGENTS_WEBSOCKET_URL,
  'ws://localhost:8080/chat/ws',
  process.env.NEXT_PUBLIC_AGENTS_PREVIEW_WS, // e.g., "wss://<branch_name>.agents-preview.gigaml.net/chat/ws"
);
export const AGENTS_BACKEND_URL: string = getPreviewUrl(
  process.env.NEXT_PUBLIC_AGENTS_BACKEND_URL,
  'http://localhost:8080',
  process.env.NEXT_PUBLIC_AGENTS_PREVIEW, // e.g., "https://<branch_name>.agents-preview.gigaml.net"
);
