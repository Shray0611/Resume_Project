import { QueryClient } from '@tanstack/react-query';

/** How long list/detail data is treated as fresh (no refetch on remount). */
export const STALE_TIME_MS = 3 * 60 * 1000;

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: STALE_TIME_MS,
      gcTime: 10 * 60 * 1000,
      refetchOnWindowFocus: false,
      retry: 1,
    },
  },
});