import {
  Table,
  TableBody,
  TableCell,
  TableFooter,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { PricedItem } from '@/types/billing';

interface BillingUsageTableProps {
  pricedItems: PricedItem[];
  totalCostUsd: string;
}

export const BillingUsageTable: React.FC<BillingUsageTableProps> = ({
  pricedItems,
  totalCostUsd,
}) => {
  const formatCurrency = (value: string | number) => {
    const numValue = typeof value === 'string' ? parseFloat(value) : value;
    return `$${numValue}`;
  };

  return (
    <div
      className="bg-gradient-to-t from-neutral-400/10 dark:from-slate-500/10 to-transparent backdrop-blur-xl rounded-xl
                       shadow-lg border border-border/60"
    >
      {/* Header */}
      <div className="px-6 py-4 border-b border-border/60">
        <h2 className="text-lg font-semibold text-primary">Usage Details</h2>
        <p className="text-sm text-secondary mt-1">
          Detailed breakdown of all charges for the selected period
        </p>
      </div>

      {/* Table */}
      <div className="p-6">
        <div className="overflow-x-auto">
          <Table>
            <TableHeader>
              <TableRow className="border-border/60 hover:bg-secondary/10">
                <TableHead className="text-secondary">Description</TableHead>
                <TableHead className="text-right text-secondary">Unit Price</TableHead>
                <TableHead className="text-right text-secondary">Amount</TableHead>
                <TableHead className="text-right text-secondary">Cost</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {pricedItems.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={4} className="text-center py-12">
                    <div className="text-secondary">
                      <p className="text-base">No usage data for the selected period</p>
                      <p className="text-sm mt-2 text-secondary/80">
                        Try selecting a different time range or team
                      </p>
                    </div>
                  </TableCell>
                </TableRow>
              ) : (
                pricedItems.map((item) => (
                  <TableRow
                    key={item.sku_code}
                    className="border-border/60 hover:bg-secondary/20 transition-colors"
                  >
                    <TableCell className="font-medium text-primary">
                      <div className="flex flex-col">
                        <span>{item.name}</span>
                        {item.commitment_applied && item.min_monthly_commitment_usd && (
                          <span className="text-xs text-amber-500 dark:text-amber-300 mt-1">
                            Minimum commitment applied:{' '}
                            {formatCurrency(item.min_monthly_commitment_usd)}
                            {item.usage_cost_usd && (
                              <>
                                {' '}
                                <span className="text-secondary">
                                  (usage would be {formatCurrency(item.usage_cost_usd)})
                                </span>
                              </>
                            )}
                          </span>
                        )}
                      </div>
                    </TableCell>
                    <TableCell className="text-right text-secondary">
                      {formatCurrency(item.unit_price_usd)}
                    </TableCell>
                    <TableCell className="text-right text-secondary">
                      <span className="font-semibold text-primary">
                        {item.sku_count.toLocaleString()}
                      </span>
                      <span className="ml-1 text-secondary/80">{item.unit_name}</span>
                    </TableCell>
                    <TableCell className="text-right font-medium text-primary">
                      {formatCurrency(item.cost_usd)}
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
            {pricedItems.length > 0 && (
              <TableFooter>
                <TableRow className="border-t-2 border-border bg-secondary/30 hover:bg-secondary/40">
                  <TableCell colSpan={3} className="font-bold text-primary">
                    Total
                  </TableCell>
                  <TableCell className="text-right">
                    <span className="text-2xl font-bold text-primary">
                      {formatCurrency(totalCostUsd)}
                    </span>
                  </TableCell>
                </TableRow>
              </TableFooter>
            )}
          </Table>
        </div>
      </div>
    </div>
  );
};
