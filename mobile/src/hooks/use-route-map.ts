import { useQuery } from '@tanstack/react-query';

import { LIVE_REFRESH_MS } from '@/hooks/use-arrivals';
import { getRouteMap, getVehicles } from '@/lib/api';

/** Lines to draw for a route direction (changes only with a new timetable). */
export function useRouteMap(routeId: string, directionId: number) {
  return useQuery({
    queryKey: ['route-map', routeId, directionId],
    queryFn: () => getRouteMap(routeId, directionId),
    staleTime: 60 * 60 * 1000,
  });
}

/** Buses or streetcars on the route now, refreshed every 20 seconds. */
export function useVehicles(routeId: string, directionId: number, enabled = true) {
  return useQuery({
    queryKey: ['vehicles', routeId, directionId],
    queryFn: () => getVehicles(routeId, directionId),
    refetchInterval: LIVE_REFRESH_MS,
    staleTime: LIVE_REFRESH_MS / 2,
    enabled,
  });
}
