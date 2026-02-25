'use client';

import SlackAuthCallback from '../../(callbacks)/SlackAuthCallback';
import Loading from '@/app/components/base/loading';
import React, { Suspense } from 'react';

const SlackAuthCallbackPage = () => {
  return (
    <Suspense
      fallback={
        <div className="flex justify-center items-center h-screen">
          <Loading type="app" />
        </div>
      }
    >
      <SlackAuthCallback />
    </Suspense>
  );
};

export default SlackAuthCallbackPage;
