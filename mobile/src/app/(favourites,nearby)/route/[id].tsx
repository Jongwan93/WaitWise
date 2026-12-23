import { Stack, useLocalSearchParams } from 'expo-router';
import { useEffect } from 'react';

import { type Favourite, useFavourites } from '@/hooks/use-favourites';
import type { Mode } from '@/lib/api';
import { RouteScreen } from '@/screens/route';

type Params = {
  id: string;
  direction: string;
  stop: string;
  stop_name: string;
  short_name: string;
  headsign: string;
  mode: Mode;
  color: string;
  /** 'widget' when opened from the home screen widget. */
  from?: string;
};

export default function RouteMapScreen() {
  const p = useLocalSearchParams<Params>();
  const route: Favourite = {
    route_id: p.id,
    direction_id: Number(p.direction ?? 0),
    stop_id: p.stop,
    stop_name: p.stop_name ?? '',
    short_name: p.short_name ?? p.id,
    headsign: p.headsign ?? '',
    mode: p.mode ?? 'bus',
    color: p.color ?? '',
  };

  // Route rows record the open themselves. Wait for the saved history: it
  // would replace an open recorded before it is loaded.
  const { loaded, recordOpen } = useFavourites();
  const { route_id, direction_id, stop_id } = route;
  const fromWidget = p.from === 'widget';
  useEffect(() => {
    if (fromWidget && loaded) recordOpen({ route_id, direction_id, stop_id });
  }, [fromWidget, loaded, recordOpen, route_id, direction_id, stop_id]);

  return (
    <>
      <Stack.Screen options={{ title: route.mode === 'subway' ? `Line ${route.short_name}` : route.short_name }} />
      <RouteScreen route={route} />
    </>
  );
}
