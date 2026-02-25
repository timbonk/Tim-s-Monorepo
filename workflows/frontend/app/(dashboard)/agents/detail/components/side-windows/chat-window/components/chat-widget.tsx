'use client';

import useIsUserInGiga from '@/hooks/auth/useIsGigaEmployee';
import Script from 'next/script';
import { useEffect } from 'react';

// TODO: Deploy a chatbox widget package so that we can import these types - along with the window declaration below.
// https://linear.app/gigaml/issue/ENG-1350/deploy-a-chatbox-widget-package-so-that-other-apps-can-import-the
declare global {
  interface Window {
    CHAT_WIDGET_CONFIG?: {
      // API requirements
      agent_id: string;
      // Copy Personalization
      company_name: string;
      welcome_message?: string;
      tagline: string;
      icon_url: string;
      //  TODO: Change to CSS variables
      primary_color: string;
      primary_text_color: string;
      secondary_color: string;
      secondary_text_color: string;
    };
  }
}

const ChatWidget = () => {
  const isUserInGiga = useIsUserInGiga();

  useEffect(() => {
    if (typeof window === 'undefined') return;
    // Ensure environment variables are set on window before script execution
    window.CHAT_WIDGET_CONFIG = {
      agent_id: 'agent_99c482d8-54c0-4326-a92f-36c439213828',
      company_name: 'Giga',
      welcome_message: 'Message...',
      tagline: 'Ready when you are.',
      icon_url: 'https://gigaml-logo.s3.us-east-1.amazonaws.com/testLogo.png',
      primary_color: '#000',
      primary_text_color: '#fff',
      secondary_color: 'rgb(245 245 245)',
      secondary_text_color: '#000',
    };
  }, []);

  if (!isUserInGiga) return null;

  return (
    <Script
      src="https://widget.gigaml.com/inject-gigaml.js"
      strategy="lazyOnload"
      id="gigaml-widget"
    />
  );
};

export default ChatWidget;
