'use client';

import { AuthService, IntegrationModalProps } from '../types';
import { disconnectSlack, disconnectZendesk } from '@/api/triggers';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from '@/components/ui/dialog';
import { Separator } from '@/components/ui/separator';
import { SLACK_CLIENT_ID, SLACK_REDIRECT_URI, SLACK_SCOPE } from '@/config';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { useAtomValue } from 'jotai';
import { ExternalLink } from 'lucide-react';
import { SlackRoutingManager } from './slack-routing/SlackRoutingManager';

export const IntegrationModal = ({
  integration,
  isOpen,
  onClose,
  setZendeskModalOpen,
}: IntegrationModalProps) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent
        className={
          integration.id === 'slack' && integration.connected
            ? 'sm:max-w-[800px]'
            : 'sm:max-w-[500px]'
        }
      >
        <DialogHeader>
          <DialogTitle className="flex items-center space-x-2">
            <div className="relative h-10 w-10 rounded-md overflow-hidden">
              {integration.id === 'slack' ? (
                <div className="bg-[#4A154B] rounded-md p-2 flex items-center justify-center">
                  <integration.logo size={28} color="white" />
                </div>
              ) : (
                <integration.logo size={40} />
              )}
            </div>
            <span>{integration.name} Integration</span>
          </DialogTitle>
          <DialogDescription>{integration.description}</DialogDescription>
        </DialogHeader>

        <div className="py-6 space-y-6">
          <div className="flex items-center justify-between">
            <div className="space-y-1">
              <h4 className="text-sm font-semibold">Status</h4>
              <p className="text-sm text-muted-foreground">
                {integration.connected ? 'Connected' : 'Not connected'}
              </p>
            </div>
            {integration.connected ? (
              <Button
                variant="destructive"
                onClick={() => handleDisconnect(integration.id, accessToken as string)}
              >
                Disconnect
              </Button>
            ) : (
              <Button
                variant="default"
                className="border border-border text-gray-200 hover:bg-background/10 h bg-transparent"
                onClick={() =>
                  handleAuth(integration.id, accessToken as string, setZendeskModalOpen)
                }
              >
                Connect
              </Button>
            )}
          </div>

          {integration.id === 'slack' && integration.connected && <SlackRoutingManager />}
        </div>

        <Separator />

        <DialogFooter className="sm:justify-between">
          <Button
            variant="outline"
            size="sm"
            onClick={() => window.open(integration.website, '_blank')}
          >
            <ExternalLink className="mr-2 h-4 w-4" />
            Visit {integration.name}
          </Button>
          <Button size="sm" onClick={onClose}>
            Close
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

const handleAuth = (
  service: AuthService,
  accessToken: string,
  setZendeskModalOpen: (open: boolean) => void,
) => {
  if (!accessToken) {
    alert('Authentication error. Please try again.');
    return;
  }

  let authUrl = '';

  switch (service) {
    case 'zendesk':
      setZendeskModalOpen(true);
      break;
    case 'slack':
      authUrl = getSlackAuthUrl();
      break;
  }

  if (authUrl) {
    window.location.href = authUrl;
  }
};

const handleDisconnect = async (service: AuthService, accessToken: string) => {
  if (!accessToken) {
    alert('Authentication error. Please try again.');
    return;
  }

  const isConfirmed = window.confirm(`Are you sure you want to disconnect ${service}?`);
  if (!isConfirmed) return;

  try {
    switch (service) {
      case 'zendesk':
        await disconnectZendesk(accessToken);
        window.location.reload();
        break;
      case 'slack':
        await disconnectSlack(accessToken);
        window.location.reload();
        break;
    }
  } catch (error) {
    console.error(`Error disconnecting ${service}:`, error);
  }
};

const getSlackAuthUrl = () => {
  const slackClientId = SLACK_CLIENT_ID;
  const slackRedirectUri = encodeURIComponent(SLACK_REDIRECT_URI);
  const slackScope = encodeURIComponent(SLACK_SCOPE);
  return `https://slack.com/oauth/v2/authorize?client_id=${slackClientId}&scope=${slackScope}&redirect_uri=${slackRedirectUri}`;
};
