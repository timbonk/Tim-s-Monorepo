'use client';

import PageHeader from '@/components/typography/PageHeader';
import { IntegrationGrid } from './components/integration-grid';
import React from 'react';
import PageContainer from '@/components/containers/PageContainer';
import { AuthRole } from '@/types/auth';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';

const ExternalPage = () => {
  return (
    <PageContainer>
      <PageHeader
        title="Integrations"
        subtitle="Supercharge your workflow and connect the tools you and your team uses every day."
      />
      <div className="flex justify-end pb-4">
        <a href="/external/domains" className="text-sm font-medium text-primary hover:underline">
          Manage email domains
        </a>
      </div>
      <IntegrationGrid />
    </PageContainer>
  );
};

export default withProtectedRoute(ExternalPage, AuthRole.INTERNAL_OWNER);
