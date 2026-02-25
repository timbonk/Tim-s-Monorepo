import path from 'path';
import { fileURLToPath } from 'url';
import { createVanillaExtractPlugin } from '@vanilla-extract/next-plugin';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const withVanillaExtract = createVanillaExtractPlugin();

/** @type {import('next').NextConfig} */
const nextConfig = {
  output: process.env.NEXT_OUTPUT_STANDALONE === 'true' ? 'standalone' : undefined,
  distDir: 'dist',
  webpack: (config) => {
    config.resolve.alias['@analytics-service'] = path.resolve(
      __dirname,
      '../../analytics_service/src',
    );

    const defaultSvgRule = config.module.rules.find((rule) => rule.test?.test?.('.svg'));
    if (defaultSvgRule) {
      defaultSvgRule.exclude = /packages\//;
    }
    config.module.rules.push({
      test: /\.svg$/i,
      issuer: /packages\//,
      use: ['@svgr/webpack'],
    });

    return config;
  },
  compiler: {
    removeConsole: false,
  },
  transpilePackages: ['shiki', 'geist'],
  env: {
    NEXT_PUBLIC_VERCEL_ENV: process.env.VERCEL_ENV || 'development',
    NEXT_PUBLIC_VERCEL_GIT_COMMIT_REF: process.env.VERCEL_GIT_COMMIT_REF || '',
  },
  images: {
    remotePatterns: [
      {
        protocol: 'https',
        hostname: '**',
      },
    ],
  },
  // STOP - Any changes made here should be made in the giga_support settings.py AND production.py
  async headers() {
    // Disable CSP when running behind an ngrok tunnel
    const disableCSP = process.env.NGROK === 'true' || process.env.DISABLE_CSP === 'true';

    return [
      {
        source: '/:path*',
        headers: [
          {
            key: 'X-Frame-Options',
            value: 'DENY',
          },
          ...(!disableCSP
            ? [
                {
                  key: 'Content-Security-Policy',
                  value: [
                    "default-src 'self'",
                    "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://us-assets.i.posthog.com https://widget.gigaml.com/inject-gigaml.js https://connect.facebook.net",
                    "style-src 'self' 'unsafe-inline'",
                    "img-src 'self' data: blob: https://lh3.googleusercontent.com *.googleusercontent.com gigaml-logo.s3.us-east-1.amazonaws.com *.s3.amazonaws.com https://*.amazonaws.com",
                    "font-src 'self' data:",
                    "frame-ancestors 'none'",
                    "connect-src 'self' ws: wss: http://* https://83908137.propelauthtest.com https://auth.gigaml.net https://auth.gigaml.com localhost:* https://app.posthog.com *.s3.amazonaws.com https://*.amazonaws.com https://*.azurewebsites.net",
                    "media-src 'self' blob: *.s3.amazonaws.com https://*.amazonaws.com",
                    "worker-src 'self' blob: data:",
                    'block-all-mixed-content',
                  ].join('; '),
                },
              ]
            : []),
          {
            key: 'Permissions-Policy',
            value: [
              'accelerometer=()',
              'camera=()',
              'geolocation=()',
              'gyroscope=()',
              'magnetometer=()',
              'microphone=(self)',
              'payment=()',
              'usb=()',
              'interest-cohort=()',
            ].join(', '),
          },
          {
            key: 'X-Content-Type-Options',
            value: 'nosniff',
          },
          {
            key: 'X-XSS-Protection',
            value: '1; mode=block',
          },
          {
            key: 'Referrer-Policy',
            value: 'strict-origin-when-cross-origin',
          },
        ],
      },
    ];
  },
  async rewrites() {
    return [];
  },
};

export default withVanillaExtract(nextConfig);
