import React from 'react';
import { Button } from '@/components/ui/button';
import type { DomainRecord } from '@/app/(dashboard)/external/domains/types';
import { Copy } from 'lucide-react';
import { handleCopyText } from '@/app/utils/userActions/clipboard/copyText';

interface DomainRecordsSectionProps {
  records: DomainRecord[];
}

export const DomainRecordsSection: React.FC<DomainRecordsSectionProps> = ({ records }) => {
  return (
    <section className="space-y-3">
      <div className="flex items-center justify-between">
        <p className="text-sm font-medium">DNS records</p>
        <p className="text-xs text-muted-foreground">
          Add these records at your DNS provider, then trigger verification.
        </p>
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        {records && records.length > 0 ? (
          records.map((record, idx) => (
            <div
              key={`${record.name || 'record'}-${idx}`}
              className="space-y-2 rounded-md border border-border/60 bg-muted/20 p-3"
            >
              <div className="flex items-center justify-between text-xs text-muted-foreground">
                <span>{record.type || 'CNAME'}</span>
                <div className="flex items-center gap-2">
                  {typeof record.priority === 'number' && <span>Priority {record.priority}</span>}
                  {record.ttl ? <span>TTL {record.ttl}</span> : null}
                </div>
              </div>
              <div className="space-y-1">
                <p className="break-all text-xs font-medium">{record.name || '—'}</p>
                <p className="break-all text-xs text-muted-foreground">{record.value || '—'}</p>
              </div>
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  className="gap-1"
                  onClick={() => handleCopyText(record.name || '', 'Record name')}
                  disabled={!record.name}
                >
                  <Copy className="h-3 w-3" />
                  Name
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  className="gap-1"
                  onClick={() => handleCopyText(record.value || '', 'Record value')}
                  disabled={!record.value}
                >
                  <Copy className="h-3 w-3" />
                  Value
                </Button>
              </div>
            </div>
          ))
        ) : (
          <p className="text-xs text-muted-foreground">
            No DNS records are currently available for this domain.
          </p>
        )}
      </div>
    </section>
  );
};
