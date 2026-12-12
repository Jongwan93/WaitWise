import { useQuery } from '@tanstack/react-query';
import { FlatList, StyleSheet } from 'react-native';

import { RouteRow } from '@/components/route-row';
import { StateMessage } from '@/components/state-message';
import { MaxContentWidth, Spacing } from '@/constants/theme';
import { favouriteKey, type Favourite } from '@/hooks/use-favourites';
import { getPlaceRoutes } from '@/lib/api';

/** Every route and direction at a station or stop, with live arrivals and stars. */
export function PlaceRoutes({ placeId }: { placeId: string }) {
  const { data, error, refetch } = useQuery({
    queryKey: ['place', placeId],
    queryFn: () => getPlaceRoutes(placeId),
    staleTime: 60 * 60 * 1000, // routes only change with a new timetable
  });

  if (data === undefined) {
    if (error) {
      return (
        <StateMessage
          title="Could not load routes"
          message={error.message}
          action={{ label: 'Try again', onPress: () => refetch() }}
        />
      );
    }
    return <StateMessage loading />;
  }

  const routes: Favourite[] = data.routes.map((r) => ({
    stop_id: r.stop_id,
    stop_name: r.stop_name,
    route_id: r.route_id,
    short_name: r.short_name,
    direction_id: r.direction_id,
    headsign: r.headsign,
    mode: r.mode,
    color: r.color,
  }));
  // A station has several platforms; name them. A single stop does not need it.
  const showStop = new Set(routes.map((r) => r.stop_id)).size > 1;

  return (
    <FlatList
      data={routes}
      keyExtractor={favouriteKey}
      renderItem={({ item }) => <RouteRow route={item} showStop={showStop} />}
      contentInsetAdjustmentBehavior="automatic"
      contentContainerStyle={styles.list}
      ListEmptyComponent={<StateMessage title="No routes stop here" />}
    />
  );
}

const styles = StyleSheet.create({
  list: {
    gap: Spacing.two,
    padding: Spacing.four,
    width: '100%',
    maxWidth: MaxContentWidth,
    alignSelf: 'center',
  },
});
