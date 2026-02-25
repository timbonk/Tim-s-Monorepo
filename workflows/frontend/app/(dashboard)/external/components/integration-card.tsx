'use client';

import { Integration, IntegrationCardProps } from '../types';
import { IntegrationModal } from './integration-modal';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardFooter } from '@/components/ui/card';
import { useState } from 'react';
import ZendeskAuthModal from './zendesk-auth-modal';

// moved to shared external/types

export const IntegrationCard = ({ integration }: IntegrationCardProps) => {
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [zendeskModalOpen, setZendeskModalOpen] = useState(false);

  return (
    <>
      <Card className="relative flex flex-col justify-between group hover:shadow-lg transition-shadow h-56 border-border/60">
        <CardContent className="h-3/5 p-6">
          <div className="flex items-start gap-4">
            <div className="relative h-12 w-12 rounded-lg overflow-hidden ring-1 ring-border flex items-center justify-center bg-background">
              <integration.logo />
            </div>

            <div className="space-y-1">
              <h3 className="font-semibold text-lg leading-tight">{integration.name}</h3>
              <p className="text-sm text-muted-foreground line-clamp-2">
                {integration.description}
              </p>
            </div>
          </div>
        </CardContent>
        <CardFooter className="h-2/5 px-6 py-4 flex justify-between items-center bg-muted/20">
          {integration.connected ? (
            <span className="text-sm font-medium text-green-600 hover:bg-green-600/10 rounded-md px-3 py-1.5">
              Connected
            </span>
          ) : (
            <span className="text-sm font-medium text-red-600 hover:bg-red-600/10 rounded-md px-3 py-1.5">
              Not connected
            </span>
          )}
          <Button
            variant="outline"
            className="hover:bg-background"
            onClick={() => setIsModalOpen(true)}
          >
            Details
          </Button>
        </CardFooter>
      </Card>

      <IntegrationModal
        integration={integration}
        isOpen={isModalOpen}
        onClose={() => {
          setIsModalOpen(false);
        }}
        setZendeskModalOpen={setZendeskModalOpen}
      />

      <ZendeskAuthModal isOpen={zendeskModalOpen} onClose={() => setZendeskModalOpen(false)} />
    </>
  );
};
