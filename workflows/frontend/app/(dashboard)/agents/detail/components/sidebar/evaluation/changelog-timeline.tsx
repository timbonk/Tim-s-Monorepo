import { TextContainer } from '@/components/containers/TextContainer';
import { Heading5 } from '@/components/typography/brand';
import { Badge } from '@/components/ui/badge';
import { Loader2, ScrollText, GitBranch, Beaker, Edit3 } from 'lucide-react';
import { ChangeLog } from '../../../../types';
import { useChangeLogs } from '../../../../hooks/useChangeLogs';
import { selectedAgentAtom } from '@/jotai/agents';
import { useAtomValue } from 'jotai';
import { formatTimeFromNow } from '@/lib/formatters/formatTimeFromNow';
import { EmptyCard } from '@/app/components/cards/emptyCard';

const ChangelogTimeline = () => {
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const templateId = selectedAgent?.agent_template?.id || '';
  const { logs, isLoading, loadMore, hasMore } = useChangeLogs(templateId);

  // Get icon for each event type
  const getEventIcon = (eventType: string) => {
    switch (eventType) {
      case 'VERSION_PUBLISHED':
        return <GitBranch className="w-3 h-3" />;
      case 'EXPERIMENT_EVENT':
        return <Beaker className="w-3 h-3" />;
      case 'MANUAL_NOTE':
        return <Edit3 className="w-3 h-3" />;
      default:
        return <ScrollText className="w-3 h-3" />;
    }
  };

  // Get badge style for each event type - lighter tints for better contrast
  const getBadgeStyle = (eventType: string) => {
    switch (eventType) {
      case 'VERSION_PUBLISHED':
        return 'bg-blue-500/20 text-blue-300 border-0';
      case 'EXPERIMENT_EVENT':
        return 'bg-purple-500/20 text-purple-300 border-0';
      case 'MANUAL_NOTE':
        return 'bg-amber-500/20 text-amber-300 border-0';
      default:
        return 'bg-background-secondary/20 text-secondary border-0';
    }
  };

  // Get dot color for timeline
  const getDotColor = (eventType: string) => {
    switch (eventType) {
      case 'VERSION_PUBLISHED':
        return 'bg-blue-500';
      case 'EXPERIMENT_EVENT':
        return 'bg-purple-500';
      case 'MANUAL_NOTE':
        return 'bg-amber-500';
      default:
        return 'bg-border';
    }
  };

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5 subheader="Version history and important events" isBorder={true}>
        Changelog
      </Heading5>

      {isLoading && (
        <div className="flex justify-center items-center py-12">
          <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
        </div>
      )}

      {!isLoading && logs.length === 0 && (
        <div className="flex items-center justify-center py-12">
          <EmptyCard
            icon={ScrollText}
            header="No changelog entries yet"
            description="Published versions, experiments, or manual notes will appear here."
          />
        </div>
      )}

      {!isLoading && logs.length > 0 && (
        <div className="relative">
          {/* Timeline spine */}
          <div className="absolute left-[140px] top-0 bottom-0 w-px bg-border"></div>

          <div className="space-y-6">
            {logs.map((log: ChangeLog, index: number) => (
              <div key={log.id} className="relative grid grid-cols-[140px_1fr] gap-6 group">
                {/* Timestamp column */}
                <div className="text-right pr-6">
                  <time className="text-sm text-secondary">
                    {formatTimeFromNow(log.created_at).text}
                  </time>
                </div>

                {/* Dot on timeline */}
                <div className="absolute left-[140px] top-2 -translate-x-1/2">
                  <div
                    className={`w-2.5 h-2.5 rounded-full ${getDotColor(log.event_type)} ring-4 ring-[#0a0a0a]`}
                  ></div>
                </div>

                {/* Content card */}
                <div className="bg-background-secondary/50 rounded-lg p-5 border border-border hover:border-border transition-colors">
                  {/* Header row */}
                  <div className="flex items-center justify-between mb-3">
                    <div className="flex items-center gap-2">
                      <Badge
                        className={`inline-flex items-center px-2 py-0.5 text-[11px] font-medium ${getBadgeStyle(log.event_type)}`}
                      >
                        <span className="mr-1">{getEventIcon(log.event_type)}</span>
                        <span className="capitalize">
                          {log.event_type.toLowerCase().replace(/_/g, ' ')}
                        </span>
                      </Badge>

                      <Badge
                        variant="outline"
                        className="text-[11px] px-2 py-0.5 border-border text-secondary"
                      >
                        {log.agent_version === null || log.agent_version === undefined
                          ? 'Draft'
                          : `v${log.agent_version}`}
                      </Badge>
                    </div>

                    <div className="flex items-center gap-2">
                      <div className="w-5 h-5 rounded-full bg-background-secondary flex items-center justify-center text-[10px] font-medium text-secondary">
                        {log.created_by_name.charAt(0).toUpperCase()}
                      </div>
                      <span className="text-xs text-secondary">{log.created_by_name}</span>
                    </div>
                  </div>

                  {/* Title */}
                  <h3 className="text-base font-medium text-primary mb-2">{log.title}</h3>

                  {/* Body */}
                  {log.body && <p className="text-sm text-secondary leading-relaxed">{log.body}</p>}
                </div>
              </div>
            ))}
          </div>

          {hasMore && (
            <div className="flex justify-center pt-6">
              <button
                className="text-sm text-muted-foreground hover:text-foreground transition-colors px-4 py-2 rounded-md hover:bg-muted/50"
                disabled={isLoading}
                onClick={loadMore}
              >
                {isLoading ? 'Loading…' : 'Show more'}
              </button>
            </div>
          )}

          {!hasMore && logs.length > 0 && (
            <div className="relative grid grid-cols-[140px_1fr] gap-6 mt-6">
              <div></div>
              {/* End dot */}
              <div className="absolute left-[140px] top-2 -translate-x-1/2">
                <div className="w-2.5 h-2.5 rounded-full bg-border ring-4 ring-background"></div>
              </div>
              <div className="text-sm text-secondary italic pt-[3px]">End of changelog</div>
            </div>
          )}
        </div>
      )}
    </TextContainer>
  );
};

export default ChangelogTimeline;
