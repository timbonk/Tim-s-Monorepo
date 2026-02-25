/**
 * QA View URL parameter serialization and deserialization
 * Follows the same pattern as ticketFilterUrlParams.ts
 */

import { QAFlagType } from '@/app/(dashboard)/qa-view/types';
import { GlobalTicketFilter } from '@/app/(dashboard)/dashboard/types';
import { parseDashboardURLParams } from './ticketFilterUrlParams';

export enum QAViewTab {
  OVERVIEW = 'overview',
  DRILLDOWN = 'drilldown',
  RUBRICS = 'rubrics',
}

export interface QAViewURLParams {
  activeTab: QAViewTab;
  drilldownFlag: QAFlagType | null;
  globalFilter: Partial<GlobalTicketFilter>;
}

/**
 * Parse QA View parameters from URL
 * Returns both QA-specific params (tab, flag) and global filter params (medium, time_range)
 */
export const parseQAViewURLParams = (params: URLSearchParams): QAViewURLParams => {
  const tab = params.get('tab');
  const flag = params.get('flag');

  // Validate tab
  let activeTab = QAViewTab.OVERVIEW;
  if (tab === QAViewTab.DRILLDOWN || tab === QAViewTab.RUBRICS) {
    activeTab = tab as QAViewTab;
  }

  // Validate drilldown flag
  let drilldownFlag: QAFlagType | null = null;
  if (flag && Object.values(QAFlagType).includes(flag as QAFlagType)) {
    drilldownFlag = flag as QAFlagType;
  }

  // Can't be in drilldown tab without a flag
  if (activeTab === QAViewTab.DRILLDOWN && !drilldownFlag) {
    activeTab = QAViewTab.OVERVIEW;
  }

  // Parse global filter params (medium, time_range, view)
  const { filter: globalFilter } = parseDashboardURLParams(params);

  return {
    activeTab,
    drilldownFlag,
    globalFilter,
  };
};

/**
 * Serialize QA View parameters to URL
 */
export const serializeQAViewURLParams = (
  activeTab: QAViewTab,
  drilldownFlag: QAFlagType | null,
): URLSearchParams => {
  const params = new URLSearchParams(window.location.search);

  // Handle tab parameter
  if (activeTab === QAViewTab.OVERVIEW) {
    params.delete('tab');
  } else {
    params.set('tab', activeTab);
  }

  // Handle drilldown flag parameter
  if (drilldownFlag) {
    params.set('flag', drilldownFlag);
  } else {
    params.delete('flag');
  }

  return params;
};
