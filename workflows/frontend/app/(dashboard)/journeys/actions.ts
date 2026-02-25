import { SERVER_ROUTES } from '@/app/routes';
import { GetJourneysResponse, JourneysTicketTableFilter, JourneyItem } from './types';
import { getAuthHeaders } from '@/lib/api-headers';

export const getJourneys = async (
  accessToken: string,
  orgId: string | undefined,
  filter: JourneysTicketTableFilter,
): Promise<GetJourneysResponse> => {
  // Use time_range from filter like tickets table does
  const timeRange = filter.time_range || {
    start_time: Date.now() - 30 * 24 * 60 * 60 * 1000, // Default to 30 days ago
    end_time: Date.now(),
    lookback: 'last_1_month' as any,
    timezone: filter.tz_str || 'UTC',
  };

  // Prepare the request body with journey steps and filters
  const body = {
    filter: {
      ...filter,
      keywords: filter.keywords ? [filter.keywords] : undefined,
      time_range: {
        start_time: timeRange.start_time,
        end_time: timeRange.end_time,
        timezone: timeRange.timezone,
        lookback: timeRange.lookback,
      },
    },
    journey_steps: filter.journey_steps || ['intent', 'call_medium', 'tag', 'resolution_status'],
  };

  try {
    const response = await fetch(SERVER_ROUTES.ANALYTICS.GET_JOURNEY, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify(body),
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const data = await response.json();

    // Transform the response to match our expected format
    const journeyItem: JourneyItem = {
      id: data.chart_data?.id || 'journey_sankey_chart',
      org_id: orgId || '',
      name: data.chart_data?.title || 'Customer Journey Flow',
      description: 'Customer journey flow analysis',
      created_at: new Date(),
      ticket_medium: filter.ticket_medium,
      total_tickets: data.pagination?.total || 0,
      ticket_ids: data.ticket_ids?.map((ticket: any) => ticket.id) || [],
      sankey_data: data.chart_data?.data?.chart_data || { nodes: [], links: [] },
    };

    const journeys = [journeyItem];

    const selectedJourney = filter.journey_id
      ? journeys.find((journey) => journey.id === filter.journey_id) || journeys[0]
      : journeys[0] || undefined;

    return {
      journeys,
      selectedJourney,
    };
  } catch (error) {
    console.error('Error fetching journeys:', error);

    // Return empty data on error
    return {
      journeys: [],
      selectedJourney: undefined,
    };
  }
};
