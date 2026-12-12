import { useQuery } from '@tanstack/react-query';

import { getArrivals } from '@/lib/api';

// The server refreshes the TTC feeds every 20 seconds
export const LIVE_REFRESH_MS = 20_000;

export function useArrivals(stopId: string, routeId: string, directionId: number, limit = 3) {
  return useQuery({
    queryKey: ['arrivals', stopId, routeId, directionId, limit],
    queryFn: () => getArrivals(stopId, routeId, directionId, limit),
    refetchInterval: LIVE_REFRESH_MS,
    staleTime: LIVE_REFRESH_MS / 2,
  });
}
