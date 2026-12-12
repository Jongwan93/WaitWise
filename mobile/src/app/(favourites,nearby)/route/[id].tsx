import { Stack, useLocalSearchParams } from 'expo-router';

import type { Favourite } from '@/hooks/use-favourites';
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
  return (
    <>
      <Stack.Screen options={{ title: route.mode === 'subway' ? `Line ${route.short_name}` : route.short_name }} />
      <RouteScreen route={route} />
    </>
  );
}
