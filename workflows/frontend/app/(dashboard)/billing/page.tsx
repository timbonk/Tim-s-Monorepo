'use client';

import { useEffect, useState } from 'react';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { AuthRole } from '@/types/auth';
import { withProtectedRoute } from '@/hooks/auth/withProtectedRoute';
import PageContainer from '@/components/containers/PageContainer';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { useBillingMetrics } from './hooks/useBillingMetrics';
import { BillingMetricCard } from './components/BillingMetricCard';
import { BillingUsageTable } from './components/BillingUsageTable';
import { useTeams } from '@/hooks/useTeams';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { AlertCircle, Download } from 'lucide-react';
import { Button } from '@/components/ui/button';
import PageHeader from '@/components/typography/PageHeader';
import { exportBillingToCsv } from './utils/exportBillingCsv';

const MONTHS = [
  { value: 1, label: 'January' },
  { value: 2, label: 'February' },
  { value: 3, label: 'March' },
  { value: 4, label: 'April' },
  { value: 5, label: 'May' },
  { value: 6, label: 'June' },
  { value: 7, label: 'July' },
  { value: 8, label: 'August' },
  { value: 9, label: 'September' },
  { value: 10, label: 'October' },
  { value: 11, label: 'November' },
  { value: 12, label: 'December' },
];

const getCurrentMonth = () => new Date().getMonth() + 1;
const getCurrentYear = () => new Date().getFullYear();
const getYearOptions = () => {
  const currentYear = getCurrentYear();
  return Array.from({ length: 5 }, (_, i) => currentYear - i);
};

const BillingPage = () => {
  const { metrics, isLoading, error, loadMetrics } = useBillingMetrics();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const { availableTeams } = useTeams();

  const [selectedMonth, setSelectedMonth] = useState(getCurrentMonth());
  const [selectedYear, setSelectedYear] = useState(getCurrentYear());

  // Team selection: default to "ALL" (org-wide)
  const [selectedTeamId, setSelectedTeamId] = useState<string>('ALL');

  useEffect(() => {
    if (!accessToken) return; // wait for auth before first load
    const teamId = selectedTeamId === 'ALL' ? undefined : selectedTeamId;
    loadMetrics({ year: selectedYear, month: selectedMonth }, teamId);
  }, [selectedYear, selectedMonth, selectedTeamId, accessToken, loadMetrics]);

  return (
    <PageContainer>
      <div className="flex flex-col overflow-hidden" style={{ height: 'calc(100vh - 32px)' }}>
        {/* Header with title and controls */}
        <div className="flex items-center justify-between mb-6">
          <PageHeader title="Billing Dashboard" />
          <div className="flex items-center gap-3">
            <Select
              value={selectedMonth.toString()}
              onValueChange={(v) => setSelectedMonth(parseInt(v))}
            >
              <SelectTrigger className="w-[150px] bg-secondary/50 border-border">
                <SelectValue placeholder="Select month" />
              </SelectTrigger>
              <SelectContent>
                {MONTHS.map((month) => (
                  <SelectItem key={month.value} value={month.value.toString()}>
                    {month.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Select
              value={selectedYear.toString()}
              onValueChange={(v) => setSelectedYear(parseInt(v))}
            >
              <SelectTrigger className="w-[120px] bg-secondary/50 border-border">
                <SelectValue placeholder="Select year" />
              </SelectTrigger>
              <SelectContent>
                {getYearOptions().map((year) => (
                  <SelectItem key={year} value={year.toString()}>
                    {year}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Select value={selectedTeamId} onValueChange={(v) => setSelectedTeamId(v)}>
              <SelectTrigger className="w-[220px] bg-secondary/50 border-border">
                <SelectValue placeholder="All teams" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="ALL">All teams</SelectItem>
                {availableTeams.map((t) => (
                  <SelectItem key={t.id} value={t.id}>
                    {t.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                const teamName =
                  selectedTeamId === 'ALL'
                    ? 'All-teams'
                    : (availableTeams.find((t) => t.id === selectedTeamId)?.name ?? 'Unknown');
                exportBillingToCsv(
                  metrics?.priced_items ?? [],
                  selectedMonth,
                  selectedYear,
                  teamName,
                );
              }}
              disabled={!metrics?.priced_items?.length || isLoading}
            >
              <Download className="h-4 w-4 mr-2" />
              Export CSV
            </Button>
          </div>
        </div>

        {/* Error Alert */}
        {error && (
          <Alert variant="destructive" className="mb-4 flex items-start gap-2">
            <AlertCircle className="h-4 w-4 mt-0.5" />
            <div className="flex-1">
              <AlertDescription>{error}</AlertDescription>
            </div>
            <Button
              size="sm"
              variant="outline"
              onClick={() =>
                loadMetrics(
                  { year: selectedYear, month: selectedMonth },
                  selectedTeamId === 'ALL' ? undefined : selectedTeamId,
                )
              }
            >
              Retry
            </Button>
          </Alert>
        )}

        {/* Content Area */}
        <div className="flex-1 overflow-auto">
          {isLoading ? (
            <div className="flex justify-center items-center min-h-[400px]">
              <div className="text-center">
                <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-primary mb-4"></div>
                <p className="text-secondary">Loading billing metrics...</p>
              </div>
            </div>
          ) : metrics ? (
            <div className="space-y-8">
              {/* Metrics Grid */}
              <div className="grid grid-cols-3 gap-4">
                <BillingMetricCard
                  label="Total Calls"
                  value={metrics.cards.calls_total}
                  color="blue"
                  description="Total number of calls made"
                />
                <BillingMetricCard
                  label="Billed Minutes"
                  value={metrics.cards.billed_minutes_total}
                  color="purple"
                  description="Total minutes billed"
                />
                <BillingMetricCard
                  label="SMS Sent"
                  value={metrics.cards.sms_sent_total}
                  color="green"
                  description="Total SMS messages sent"
                />
              </div>

              {/* Usage Table */}
              <BillingUsageTable
                pricedItems={metrics.priced_items}
                totalCostUsd={metrics.totals.total_cost_usd}
              />
            </div>
          ) : (
            <div className="flex justify-center items-center min-h-[400px]">
              <div className="text-center">
                <p className="text-secondary text-lg">No billing data available</p>
                <p className="text-secondary/80 mt-2">
                  Select a different period to view billing information
                </p>
              </div>
            </div>
          )}
        </div>
      </div>
    </PageContainer>
  );
};

export default withProtectedRoute(BillingPage, AuthRole.ADMIN);
