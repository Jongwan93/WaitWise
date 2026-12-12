import { useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { FlatList, Pressable, StyleSheet, Text, View } from 'react-native';

import { Card } from '@/components/card';
import { ModeBadges } from '@/components/mode-badges';
import { StateMessage } from '@/components/state-message';
import { MaxContentWidth, Spacing } from '@/constants/theme';
import { useLocation } from '@/hooks/use-location';
import { useTheme } from '@/hooks/use-theme';
import { getNearby, type Place } from '@/lib/api';
import { distanceLabel } from '@/lib/format';

export function Nearby() {
  const theme = useTheme();
  const router = useRouter();
  const location = useLocation();
  const point = location.status === 'locating' ? null : location.point;

  const { data, error, refetch, isFetching } = useQuery({
    queryKey: ['nearby', point?.lat, point?.lon],
    queryFn: () => getNearby(point!.lat, point!.lon),
    enabled: point !== null,
  });

  if (point === null) return <StateMessage loading message="Finding where you are…" />;
  if (data === undefined) {
    if (error) {
      return (
        <StateMessage
          title="Could not load stops"
          message={error.message}
          action={{ label: 'Try again', onPress: () => refetch() }}
        />
      );
    }
    return <StateMessage loading />;
  }

  const open = (place: Place) =>
    router.push({ pathname: '/place/[id]', params: { id: place.id, name: place.name } });

  return (
    <FlatList
      data={data}
      keyExtractor={(p) => p.id}
      contentInsetAdjustmentBehavior="automatic"
      contentContainerStyle={styles.list}
      refreshing={isFetching}
      onRefresh={() => (location.status === 'ready' ? location.locate() : refetch())}
      ListHeaderComponent={
        location.status === 'denied' ? (
          <View style={[styles.banner, { backgroundColor: theme.card }]}>
            <Text style={[styles.bannerText, { color: theme.textSecondary }]}>
              Location is off, so these are stops near {point.label}.
            </Text>
            <Pressable onPress={location.locate} hitSlop={8}>
              <Text style={[styles.bannerAction, { color: theme.accent }]}>Use my location</Text>
            </Pressable>
          </View>
        ) : undefined
      }
      renderItem={({ item }) => (
        <Card onPress={() => open(item)}>
          <View style={styles.body}>
            <Text style={[styles.name, { color: theme.text }]} numberOfLines={2}>
              {item.name}
            </Text>
            <View style={styles.meta}>
              <ModeBadges modes={item.modes} />
              <Text style={[styles.routes, { color: theme.textSecondary }]} numberOfLines={2}>
                {item.directions?.length
                  ? item.directions.map((g, i) => (
                      <Text key={g.direction}>
                        {i > 0 ? ' · ' : ''}
                        <Text style={[styles.direction, { color: theme.text }]}>
                          {ARROW[g.direction]} {g.direction}bound
                        </Text>{' '}
                        {g.routes.join(', ')}
                      </Text>
                    ))
                  : item.routes.join(', ')}
              </Text>
            </View>
          </View>
          <Text style={[styles.distance, { color: theme.textSecondary }]}>
            {distanceLabel(item.distance_m)}
          </Text>
        </Card>
      )}
      ListEmptyComponent={
        <StateMessage
          title="No stops within 500 m"
          message="Try again from somewhere else in Toronto."
          action={{ label: 'Refresh', onPress: () => location.locate() }}
        />
      }
    />
  );
}

// Which way the routes go, so the stops on either side of a street (same name) can be told apart
const ARROW = { North: '↑', South: '↓', East: '→', West: '←' } as const;

const styles = StyleSheet.create({
  list: {
    gap: Spacing.two,
    padding: Spacing.four,
    width: '100%',
    maxWidth: MaxContentWidth,
    alignSelf: 'center',
  },
  banner: { padding: Spacing.three, borderRadius: 10, gap: 4, marginBottom: Spacing.two },
  bannerText: { fontSize: 14 },
  bannerAction: { fontSize: 14, fontWeight: '600' },
  body: { flex: 1, minWidth: 0, gap: 4 },
  name: { fontSize: 16, fontWeight: '600' },
  meta: { flexDirection: 'row', alignItems: 'center', gap: Spacing.two },
  routes: { flex: 1, fontSize: 13 },
  direction: { fontWeight: '600' },
  distance: { fontSize: 13, fontVariant: ['tabular-nums'] },
});
