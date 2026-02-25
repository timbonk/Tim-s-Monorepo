'use client';

import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { API_PREFIX } from '@/config';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Loader2 } from 'lucide-react';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { EXTERNAL_API_ROUTE } from '@/constants/apis.ts/internal-routes/routes';
import { EXTERNAL_SLACK_AUTH_CALLBACK } from '@/constants/apis.ts/internal-routes/external';
import { getAuthHeaders } from '@/lib/api-headers';

const SlackAuthCallback: React.FC = () => {
  const [status, setStatus] = useState<'loading' | 'success' | 'error'>('loading');
  const [code, setCode] = useState<string | null>(null);
  const router = useRouter();
  const accessToken = useAtomValue(activeOrgTokenAtom);

  useEffect(() => {
    const searchParams = new URLSearchParams(window.location.search);
    const codeParam = searchParams.get('code');
    setCode(codeParam);

    if (codeParam && accessToken) {
      exchangeCodeForTokens(codeParam);
    } else if (!codeParam) {
      setStatus('error');
    }
  }, [accessToken]);

  const exchangeCodeForTokens = async (code: string) => {
    console.log('exchangeCodeForTokens', code);
    console.log('accessToken', accessToken);

    if (!accessToken) {
      console.error('Access token is not available');
      setStatus('error');
      return;
    }

    try {
      const response = await fetch(
        `${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_SLACK_AUTH_CALLBACK}`,
        {
          method: 'POST',
          headers: getAuthHeaders({ accessToken: accessToken }),
          body: JSON.stringify({ code }),
        },
      );

      if (response.ok) {
        setStatus('success');
        router.push('/external');
      } else {
        setStatus('error');
      }
    } catch (error) {
      console.error('Error exchanging code for tokens:', error);
      setStatus('error');
    }
  };

  return (
    <div className="flex items-center justify-center min-h-screen">
      <Card className="w-[350px]">
        <CardHeader>
          <CardTitle>Slack Authentication</CardTitle>
          <CardDescription>Connecting your Slack account</CardDescription>
        </CardHeader>
        <CardContent>
          {status === 'loading' && (
            <div className="flex items-center space-x-2">
              <Loader2 className="h-4 w-4 animate-spin" />
              <p>Authenticating with Slack...</p>
            </div>
          )}
          {status === 'success' && (
            <p className="text-green-600">Authentication successful. Redirecting...</p>
          )}
          {status === 'error' && (
            <p className="text-red-600">Authentication failed. Please try again.</p>
          )}
        </CardContent>
      </Card>
    </div>
  );
};

export default SlackAuthCallback;
