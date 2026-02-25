import { describe, it, expect, vi, beforeEach } from 'vitest';

const TEAM_ID = '00000000-0000-0000-0000-000000000001';
const DEFAULT_SORT = { column: 'created_at', direction: 'DESC' as const };

describe('listTickets', () => {
  beforeEach(() => {
    vi.resetModules();
    vi.resetAllMocks();

    vi.doMock('src/clients/postgres/index.js', () => ({
      Analytics: { query: vi.fn() },
    }));

    vi.doMock('src/pipelines/query-builder/index.js', () => ({
      buildQuery: vi.fn().mockReturnValue({ sql: 'SELECT 1', params: [] }),
    }));
  });

  const setupMocks = async (dataRows: unknown[], total: number) => {
    const PostgresClient = await import('src/clients/postgres/index.js');
    const queryMock = vi.mocked(PostgresClient.Analytics.query);

    // First call = data query, second call = count query
    queryMock.mockResolvedValueOnce({ rows: dataRows, rowCount: dataRows.length } as never);
    queryMock.mockResolvedValueOnce({
      rows: [{ count: String(total) }],
      rowCount: 1,
    } as never);

    const { listTickets } = await import('./ticket-list.js');
    return { listTickets };
  };

  it('returns zero total_pages for empty results', async () => {
    const { listTickets } = await setupMocks([], 0);

    const result = await listTickets(TEAM_ID, null, { page: 1, itemsPerPage: 25 }, DEFAULT_SORT);

    expect(result.pagination).toEqual({
      total: 0,
      page: 1,
      items_per_page: 25,
      total_pages: 0,
      has_next: false,
      has_previous: false,
    });
    expect(result.tickets).toEqual([]);
  });

  it('computes pagination for a single page of results', async () => {
    const rows = [{ id: '1' }, { id: '2' }, { id: '3' }];
    const { listTickets } = await setupMocks(rows, 3);

    const result = await listTickets(TEAM_ID, null, { page: 1, itemsPerPage: 25 }, DEFAULT_SORT);

    expect(result.pagination).toEqual({
      total: 3,
      page: 1,
      items_per_page: 25,
      total_pages: 1,
      has_next: false,
      has_previous: false,
    });
    expect(result.tickets).toEqual(rows);
  });

  it('computes pagination for a middle page', async () => {
    const rows = [{ id: '11' }, { id: '12' }];
    const { listTickets } = await setupMocks(rows, 30);

    const result = await listTickets(TEAM_ID, null, { page: 2, itemsPerPage: 10 }, DEFAULT_SORT);

    expect(result.pagination).toEqual({
      total: 30,
      page: 2,
      items_per_page: 10,
      total_pages: 3,
      has_next: true,
      has_previous: true,
    });
  });

  it('computes has_next correctly on the last page', async () => {
    const rows = [{ id: '21' }];
    const { listTickets } = await setupMocks(rows, 21);

    const result = await listTickets(TEAM_ID, null, { page: 3, itemsPerPage: 10 }, DEFAULT_SORT);

    expect(result.pagination).toEqual({
      total: 21,
      page: 3,
      items_per_page: 10,
      total_pages: 3,
      has_next: false,
      has_previous: true,
    });
  });

  it('computes total_pages correctly when total is exactly divisible', async () => {
    const rows = [{ id: '1' }];
    const { listTickets } = await setupMocks(rows, 50);

    const result = await listTickets(TEAM_ID, null, { page: 1, itemsPerPage: 10 }, DEFAULT_SORT);

    expect(result.pagination.total_pages).toBe(5);
    expect(result.pagination.has_next).toBe(true);
  });
});
