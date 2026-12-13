import { useRouter } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { AlertNotice } from '@/components/alert-notice';
import { ArrivalTimes } from '@/components/arrival-times';
import { Card } from '@/components/card';
import { RouteChip } from '@/components/route-chip';
import { StarButton } from '@/components/star-button';
import { useArrivals } from '@/hooks/use-arrivals';
import { type Favourite, useFavourites } from '@/hooks/use-favourites';
import { useTheme } from '@/hooks/use-theme';
import { splitHeadsign } from '@/lib/headsign';

type Props = { route: Favourite; showStop?: boolean; off?: boolean };

/**
 * One route at one stop: chip, where it goes, next arrivals, service alerts and a star.
 * Opens the route map.
 * off: greyed out, for a route that is not running now (it can still be opened and starred).
 */
export function RouteRow({ route, showStop = true, off = false }: Props) {
  const theme = useTheme();
  const router = useRouter();
  const { isFavourite, toggle, recordOpen } = useFavourites();
  // The same query as ArrivalTimes, so this adds no request
  const { data } = useArrivals(route.stop_id, route.route_id, route.direction_id);
  const [alertsOpen, setAlertsOpen] = useState(false);
  const { direction, text } = splitHeadsign(route.headsign);
  const detail = [direction && `${direction}bound`, showStop && route.stop_name]
    .filter(Boolean)
    .join(' · ');

  return (
    <Card
      style={alertsOpen && styles.top}
      onPress={() => {
        recordOpen(route);
        router.push({
          pathname: '/route/[id]',
          params: {
            id: route.route_id,
            direction: String(route.direction_id),
            stop: route.stop_id,
            stop_name: route.stop_name,
            short_name: route.short_name,
            headsign: route.headsign,
            mode: route.mode,
            color: route.color,
          },
        });
      }}>
      <View style={off && styles.off}>
        <RouteChip name={route.short_name} color={route.color} mode={route.mode} />
      </View>
      <View style={[styles.body, off && styles.off]}>
        <Text style={[styles.title, { color: theme.text }]} numberOfLines={1}>
          {text}
        </Text>
        {detail ? (
          <Text style={[styles.detail, { color: theme.textSecondary }]} numberOfLines={1}>
            {detail}
          </Text>
        ) : null}
        <View style={styles.times}>
          <ArrivalTimes stopId={route.stop_id} routeId={route.route_id} directionId={route.direction_id} />
        </View>
        <AlertNotice alerts={data?.alerts} open={alertsOpen} onToggle={() => setAlertsOpen(!alertsOpen)} />
      </View>
      <StarButton on={isFavourite(route)} onPress={() => toggle(route)} />
    </Card>
  );
}

const styles = StyleSheet.create({
  body: { flex: 1, minWidth: 0, gap: 2 },
  title: { fontSize: 16, fontWeight: '600' },
  detail: { fontSize: 13 },
  times: { marginTop: 4 },
  off: { opacity: 0.45 },
  top: { alignItems: 'flex-start' },
});
