import { saveAs } from 'file-saver';
import { toast } from 'sonner';
import { PricedItem } from '@/types/billing';

/**
 * Escapes a CSV field value to handle commas, quotes, and newlines.
 * Wraps the value in double quotes if it contains special characters,
 * and escapes internal double quotes by doubling them.
 */
const escapeCsvField = (value: string | number): string => {
  const strValue = String(value);
  if (strValue.includes(',') || strValue.includes('"') || strValue.includes('\n')) {
    return `"${strValue.replace(/"/g, '""')}"`;
  }
  return strValue;
};

/**
 * Exports billing usage data to a CSV file.
 *
 * CSV columns: Description, Unit Price (USD), Quantity, Unit, Cost (USD)
 * - No currency symbols (Excel-friendly for formatting/calculations)
 * - Quantity and Unit separated for sortability
 *
 * @param pricedItems - Array of priced items from the billing response
 * @param month - Selected month (1-12)
 * @param year - Selected year
 * @param teamName - Name of the selected team (or "All teams")
 */
export const exportBillingToCsv = (
  pricedItems: PricedItem[],
  month: number,
  year: number,
  teamName: string,
): void => {
  try {
    if (!pricedItems || pricedItems.length === 0) {
      toast.error('No billing data to export');
      return;
    }

    // CSV header row
    const headers = ['Description', 'Unit Price (USD)', 'Quantity', 'Unit', 'Cost (USD)'];

    // Convert each item to a CSV row (no $ signs - Excel can format as currency)
    const rows = pricedItems.map((item) => [
      escapeCsvField(item.name),
      escapeCsvField(item.unit_price_usd),
      escapeCsvField(item.sku_count),
      escapeCsvField(item.unit_name),
      escapeCsvField(item.cost_usd),
    ]);

    // Combine headers and rows into CSV string
    const csvContent = [headers.join(','), ...rows.map((row) => row.join(','))].join('\n');

    // Create blob and trigger download
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8' });
    const monthName = new Date(year, month - 1).toLocaleString('en-US', { month: 'long' });
    const sanitizedTeamName = teamName.replace(/[^a-zA-Z0-9-_ ]/g, '').replace(/\s+/g, '-');
    const filename = `billing-usage-${monthName}-${year}-${sanitizedTeamName}.csv`;

    saveAs(blob, filename);
  } catch (err) {
    console.error('[Billing Export] Failed to export CSV', err);
    toast.error('Failed to export billing data');
  }
};
