import { DashboardView, ViewChartFilter } from './types';
import { FILTER_FIELD } from './types';
import { OrgConfigs } from '@/types/auth';

/**
 * Get view-scoped agent information from a dashboard view
 * @param view - Dashboard view with optional chart_filters
 * @param orgConfigs - Organization configs containing agent versions
 * @returns Agent info object with id, name, and template_id, or null if not scoped
 */
export const getViewScopedAgent = (
  view: DashboardView | undefined,
  orgConfigs: OrgConfigs | undefined,
): { id: string; name: string; template_id: string } | null => {
  const templateId = view?.chart_filters?.find((f) => f.field === FILTER_FIELD.AGENT_TEMPLATE)
    ?.values?.[0];

  if (!templateId || !orgConfigs?.agent_versions) {
    return null;
  }

  const agentVersionConfig = orgConfigs.agent_versions.find(
    (config) => config.agent_template_id === templateId,
  );

  if (!agentVersionConfig) {
    return null;
  }

  return {
    id: templateId,
    name: agentVersionConfig.agent_name,
    template_id: templateId,
  };
};

/**
 * Build chart filters array from agent template ID
 * @param agentTemplateId - Agent template ID or AGENT_NONE_VALUE
 * @returns Chart filters array or undefined if no agent selected
 */
export const buildChartFiltersFromAgentTemplate = (
  agentTemplateId: string,
): ViewChartFilter[] | undefined => {
  if (agentTemplateId === '__none__') {
    return undefined;
  }

  return [
    {
      field: FILTER_FIELD.AGENT_TEMPLATE,
      values: [agentTemplateId],
    },
  ];
};
