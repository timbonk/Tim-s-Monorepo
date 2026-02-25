'use client';

import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { ZENDESK_CLIENT_ID, ZENDESK_REDIRECT_URI } from '@/config';
import React, { useState } from 'react';
import { ZendeskAuthModalProps } from '../types';
import { SiZendesk } from 'react-icons/si';

// moved to shared external/types

const ZendeskAuthModal = ({ isOpen, onClose }: ZendeskAuthModalProps) => {
  const [subdomain, setSubdomain] = useState('');

  const handleConnect = () => {
    if (!subdomain) {
      alert('Please enter your Zendesk subdomain');
      return;
    }

    try {
      localStorage.setItem('zendesk_subdomain', subdomain);

      const params = new URLSearchParams({
        response_type: 'code',
        client_id: ZENDESK_CLIENT_ID,
        redirect_uri: ZENDESK_REDIRECT_URI,
        scope:
          'apps:read apps:write triggers:read triggers:write users:read tickets:read tickets:write webhooks:read webhooks:write organizations:read',
        state: subdomain,
      });

      window.location.href = `https://${subdomain}.zendesk.com/oauth/authorizations/new?${params}`;
    } catch (error) {
      console.error('Error initiating Zendesk auth:', error);
      alert('Failed to connect to Zendesk. Please try again.');
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-[500px] border-border bg-background-secondary">
        <DialogHeader className="space-y-2">
          <div className="flex justify-start mb-2">
            <SiZendesk className="h-12 w-12 text-[#17494D]" />
          </div>
          <DialogTitle className="text-2xl text-primary">Connect Zendesk</DialogTitle>
          <DialogDescription className="text-secondary">
            Connect your help desk to enable AI-powered ticket automation
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-6 pt-4">
          <div className="space-y-2">
            <div className="flex items-baseline justify-between">
              <label className="text-sm font-medium text-primary">Subdomain</label>
              <span className="text-xs text-secondary">.zendesk.com</span>
            </div>
            <Input
              type="text"
              value={subdomain}
              onChange={(e) => setSubdomain(e.target.value)}
              placeholder="your-company"
              className="bg-background-color border-border text-primary placeholder:text-placeholder"
            />
            <p className="text-xs text-secondary">
              Enter the subdomain from your Zendesk URL (e.g., if your URL is "acme.zendesk.com",
              enter "acme")
            </p>
          </div>

          <Button
            onClick={handleConnect}
            className="w-full bg-[#17494D] hover:bg-[#1A5B60] text-white font-medium"
          >
            Continue with Zendesk
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
};

export default ZendeskAuthModal;
