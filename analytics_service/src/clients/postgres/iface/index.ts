import type pg from 'pg';

export interface TypedQuery<E> {
  query: string;
}

export interface ScopedClientIface {
  query<E extends pg.QueryResultRow>(text: string, params?: any[]): Promise<pg.QueryResult<E>>;
}
