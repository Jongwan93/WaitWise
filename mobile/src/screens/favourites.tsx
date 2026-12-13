import { useQueries, useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { FlatList, Pressable, RefreshControl, StyleSheet, Text, View } from 'react-native';

import { RouteRow } from '@/components/route-row';
import { StateMessage } from '@/components/state-message';
import { MaxContentWidth, Spacing } from '@/constants/theme';
import { arrivalsQuery } from '@/hooks/use-arrivals';
import { favouriteKey, useFavourites } from '@/hooks/use-favourites';
import { useKnownPosition } from '@/hooks/use-location';
import { useTheme } from '@/hooks/use-theme';
import { orderForNow, type Point } from '@/lib/smart-order';

// The order is worked out again this often (and on pull to refresh)
const REORDER_MS = 15 * 60_000;

const epochNow = () => Math.floor(Date.now() / 1000);

export function Favourites() {
  const router = useRouter();
  const theme = useTheme();
  const queryClient = useQueryClient();
  const { favourites, loaded, opens, order, setOrder } = useFavourites();
  const position = useKnownPosition();
  const [refreshing, setRefreshing] = useState(false);
  const [now, setNow] = useState(epochNow);
  useEffect(() => {
    const timer = setInterval(() => setNow(epochNow()), REORDER_MS);
    return () => clearInterval(timer);
  }, []);

  // Where each stop is: from the arrivals the rows load anyway (same queries)
  const arrivals = useQueries({
    queries: favourites.map((f) => arrivalsQuery(f.stop_id, f.route_id, f.direction_id)),
  });
  // A string, so it changes only when a stop is first found, not on every 20 s update
  const stopsFound = JSON.stringify(
    favourites.flatMap((f, i) => {
      const stop = arrivals[i]?.data?.stop;
      return stop ? [[favouriteKey(f), stop.lat, stop.lon]] : [];
    })
  );

  // Worked out again when favourites, history, place or stops change, every
  // REORDER_MS and on pull to refresh, so rows do not move while being read
  const shown = useMemo(() => {
    if (order === 'saved') return favourites;
    const stops = new Map<string, Point>(
      (JSON.parse(stopsFound) as [string, number, number][]).map(([key, lat, lon]) => [key, { lat, lon }])
    );
    return orderForNow(favourites, favouriteKey, { opens, position, stops, now });
  }, [favourites, opens, position, order, stopsFound, now]);

  const refresh = async () => {
    setRefreshing(true);
    await queryClient.refetchQueries({ queryKey: ['arrivals'] });
    setNow(epochNow());
    setRefreshing(false);
  };

  // Wait for saved favourites before deciding the list is empty
  if (!loaded) return <StateMessage loading />;

  const header =
    favourites.length > 1 ? (
      <View style={styles.header}>
        <Text style={[styles.caption, { color: theme.textSecondary }]}>
          {order === 'now' ? 'Usual for this time first, then nearest' : 'In the order you starred them'}
        </Text>
        <Pressable
          accessibilityRole="button"
          onPress={() => setOrder(order === 'now' ? 'saved' : 'now')}
          hitSlop={8}>
          <Text style={[styles.caption, { color: theme.accent }]}>
            {order === 'now' ? 'Starred order' : 'Order for now'}
          </Text>
        </Pressable>
      </View>
    ) : undefined;

  return (
    <FlatList
      data={shown}
      keyExtractor={favouriteKey}
      renderItem={({ item }) => <RouteRow route={item} />}
      ListHeaderComponent={header}
      contentInsetAdjustmentBehavior="automatic"
      contentContainerStyle={styles.list}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={refresh} />}
      ListEmptyComponent={
        <StateMessage
          title="No favourites yet"
          message="Find a stop near you and tap ☆ next to the routes you ride every day."
          action={{ label: 'Find stops nearby', onPress: () => router.navigate('/nearby') }}
        />
      }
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
  header: { flexDirection: 'row', justifyContent: 'space-between', gap: Spacing.three },
  caption: { fontSize: 13 },
});
