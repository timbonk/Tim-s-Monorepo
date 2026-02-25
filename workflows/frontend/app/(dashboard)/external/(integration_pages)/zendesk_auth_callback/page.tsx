'use client';

import ZendeskAuthCallback from '../../(callbacks)/ZendeskAuthCallback';
import Loading from '@/app/components/base/loading';
import React, { Suspense } from 'react';

const ZendeskAuthCallbackPage = () => {
  return (
    <Suspense
      fallback={
        <div className="flex justify-center items-center h-screen">
          <Loading type="app" />
        </div>
      }
    >
      <ZendeskAuthCallback />
    </Suspense>
  );
};

export default ZendeskAuthCallbackPage;
