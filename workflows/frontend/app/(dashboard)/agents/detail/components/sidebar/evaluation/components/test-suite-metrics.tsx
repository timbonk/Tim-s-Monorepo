import { TestResult, TestResultStatus } from '@/app/(dashboard)/agents/types';
import { Card } from '@/components/ui/card';
import { BarChart3, CheckCircle2, XCircle, AlertTriangle } from 'lucide-react';
import { Body, BodySmall } from '@/components/typography/brand';

interface TestSuiteMetricsProps {
  testResults: TestResult[];
}

interface MetricCardProps {
  icon: React.ReactNode;
  iconBg: string;
  label: string;
  value: number | string;
  subtext: string;
}

const MetricCard = ({ icon, iconBg, label, value, subtext }: MetricCardProps) => {
  return (
    <Card className="px-6 py-5 bg-gradient-to-t from-neutral-400/10 dark:from-slate-500/10 to-transparent backdrop-blur-xl rounded-xl flex flex-col justify-between shadow-lg border border-border/60 hover:border-border transition-all duration-200">
      {/* Icon */}
      <div className="flex mb-4">
        <div className={`rounded-xl p-3 ${iconBg} flex items-center justify-center shadow-lg`}>
          {icon}
        </div>
      </div>

      {/* Content */}
      <div>
        <BodySmall className="mb-2 text-secondary">{label}</BodySmall>
        <div className="text-3xl font-bold text-primary mb-1">{value}</div>
        <BodySmall className="text-secondary/80">{subtext}</BodySmall>
      </div>
    </Card>
  );
};

const TestSuiteMetrics = ({ testResults }: TestSuiteMetricsProps) => {
  // Calculate metrics from test results
  const metrics = testResults.reduce(
    (acc, testResult) => {
      const simulationResults = testResult.simulation_results || [];

      simulationResults.forEach((sim) => {
        acc.total++;
        if (sim.status === TestResultStatus.PASSED) {
          acc.passed++;
        } else if (sim.status === TestResultStatus.FAILED) {
          acc.failed++;
        } else if (sim.status === TestResultStatus.DEVIATED) {
          acc.deviated++;
        }
      });

      return acc;
    },
    { total: 0, passed: 0, failed: 0, deviated: 0 },
  );

  const passRate = metrics.total > 0 ? Math.round((metrics.passed / metrics.total) * 100) : 0;

  const metricsData = [
    {
      icon: <BarChart3 className="text-white" size={20} />,
      iconBg: 'bg-gradient-to-br from-blue-500 to-blue-600',
      label: 'Pass Rate',
      value: `${passRate}%`,
      subtext: `Based on ${metrics.total} simulation${metrics.total !== 1 ? 's' : ''}`,
    },
    {
      icon: <CheckCircle2 className="text-white" size={20} />,
      iconBg: 'bg-gradient-to-br from-emerald-500 to-emerald-600',
      label: 'Simulations Passed',
      value: metrics.passed,
      subtext: 'All conditions met',
    },
    {
      icon: <XCircle className="text-white" size={20} />,
      iconBg: 'bg-gradient-to-br from-red-500 to-red-600',
      label: 'Simulations Failed',
      value: metrics.failed,
      subtext: 'Failure conditions met',
    },
    {
      icon: <AlertTriangle className="text-white" size={20} />,
      iconBg: 'bg-gradient-to-br from-yellow-500 to-yellow-600',
      label: 'Simulations Deviated',
      value: metrics.deviated,
      subtext: 'Unexpected conversation flow',
    },
  ];

  return (
    <div className="mb-6">
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {metricsData.map((metric, index) => (
          <MetricCard key={index} {...metric} />
        ))}
      </div>
    </div>
  );
};

export default TestSuiteMetrics;
