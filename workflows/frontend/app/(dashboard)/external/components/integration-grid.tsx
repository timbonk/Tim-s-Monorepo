'use client';

import { Integration } from '../types';
import { IntegrationCard } from './integration-card';
import { IntegrationGridSkeleton } from './integration-skeleton';
import { checkSlackConnection, checkZendeskConnection } from '@/api/triggers';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { useAtomValue } from 'jotai';
import { useEffect, useState } from 'react';
import Image from 'next/image';

export const IntegrationGrid = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [integrations, setIntegrations] = useState<Integration[]>([]);
  // Check which integrations are connected
  useEffect(() => {
    if (!accessToken) return;

    async function fetchIntegrations() {
      const integrations = await checkIntegrations(accessToken as string);
      setIntegrations(integrations);
    }

    fetchIntegrations();
  }, [accessToken]);

  return (
    <>
      {integrations.length === 0 && <IntegrationGridSkeleton />}

      {integrations.length !== 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
          {integrations.map((integration: Integration) => (
            <IntegrationCard key={integration.id} integration={integration} />
          ))}
        </div>
      )}
    </>
  );
};

const checkIntegrations = async (accessToken: string) => {
  const [slack, zendesk] = await Promise.all([
    checkSlackConnection(accessToken),
    checkZendeskConnection(accessToken),
  ]);

  const SlackLogo: React.FC<{ size?: number; className?: string }> = ({ size = 40, className }) => (
    <Image src="/slack.svg" alt="Slack" width={size} height={size} priority className={className} />
  );

  const ZendeskLogo: React.FC<{ size?: number; className?: string }> = ({
    size = 40,
    className,
  }) => (
    <Image
      src="/zendesk.svg"
      alt="Zendesk"
      width={size}
      height={size}
      priority
      className={className}
    />
  );

  const slackIntegration: Integration = {
    id: 'slack',
    name: 'Slack',
    description: 'Connect Slack to receive alerts and sync conversations',
    logo: SlackLogo,
    connected: slack.connected,
    website: 'https://slack.com',
  };

  const zendeskIntegration: Integration = {
    id: 'zendesk',
    name: 'Zendesk',
    description: 'Connect Zendesk to sync support tickets and customer data',
    logo: ZendeskLogo,
    connected: zendesk.connected,
    website: 'https://zendesk.com',
  };

  return [slackIntegration, zendeskIntegration];
};
