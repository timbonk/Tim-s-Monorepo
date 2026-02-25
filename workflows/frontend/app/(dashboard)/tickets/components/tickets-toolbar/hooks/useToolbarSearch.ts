import { useState, useCallback, useMemo, useEffect } from 'react';
import { useAtom } from 'jotai';
import { debounce } from 'lodash-es';
import { ticketsTicketFilterAtom } from '@/jotai/tickets';

const getKeywordsFromSearchValue = (value: string) => value.split(/\s+/).filter(Boolean);
const getSearchValueFromKeywords = (keywords?: string[]) => keywords?.join(' ') ?? '';

export function useToolbarSearch() {
  const [ticketFilter, setTicketFilter] = useAtom(ticketsTicketFilterAtom);

  const [searchValue, setSearchValue] = useState(() =>
    getSearchValueFromKeywords(ticketFilter.keywords),
  );
  const filterSearchValue = useMemo(
    () => getSearchValueFromKeywords(ticketFilter.keywords),
    [ticketFilter.keywords],
  );

  const debouncedUpdateFilter = useMemo(
    () =>
      debounce((value: string) => {
        const keywords = getKeywordsFromSearchValue(value);
        setTicketFilter((prev) => ({
          ...prev,
          keywords,
          page: 1,
        }));
      }, 500),
    [setTicketFilter],
  );

  useEffect(() => () => debouncedUpdateFilter.cancel(), [debouncedUpdateFilter]);

  useEffect(() => {
    debouncedUpdateFilter.cancel();
    setSearchValue((currentSearchValue) => {
      const normalizedCurrentSearchValue = getSearchValueFromKeywords(
        getKeywordsFromSearchValue(currentSearchValue),
      );
      return normalizedCurrentSearchValue === filterSearchValue
        ? currentSearchValue
        : filterSearchValue;
    });
  }, [debouncedUpdateFilter, filterSearchValue]);

  const handleSearchChange = useCallback(
    (value: string) => {
      setSearchValue(value);
      if (!value.trim()) {
        debouncedUpdateFilter.cancel();
        setTicketFilter((prev) => ({
          ...prev,
          keywords: [],
          page: 1,
        }));
      } else {
        debouncedUpdateFilter(value);
      }
    },
    [debouncedUpdateFilter, setTicketFilter],
  );

  return { searchValue, handleSearchChange };
}
