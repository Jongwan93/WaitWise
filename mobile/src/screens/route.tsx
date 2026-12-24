import { useState } from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { AlertNotice } from '@/components/alert-notice';
import { ArrivalTimes } from '@/components/arrival-times';
import { RouteChip } from '@/components/route-chip';
import { RouteMapView } from '@/components/route-map-view';
import { StarButton } from '@/components/star-button';
import { Radius, Spacing } from '@/constants/theme';
import { useArrivals } from '@/hooks/use-arrivals';
import { type Favourite, useFavourites } from '@/hooks/use-favourites';
import { useVehicles } from '@/hooks/use-route-map';
import { useTheme } from '@/hooks/use-theme';
import { clockLabel } from '@/lib/format';
import { splitHeadsign } from '@/lib/headsign';

const VEHICLE_NAMES = { bus: 'buses', streetcar: 'streetcars', subway: 'trains', other: 'vehicles' };

/** Map of one route direction with live vehicles, and arrivals at the chosen stop. */
export function RouteScreen({ route }: { route: Favourite }) {
  const theme = useTheme();
  // The iOS tab bar floats over the screen; on Android the screen already ends above it
  const insets = useSafeAreaInsets();
  const tabBar = Platform.OS === 'ios' ? insets.bottom : 0;
  const { isFavourite, toggle } = useFavourites();
  const isSubway = route.mode === 'subway';
  const { data: live } = useVehicles(route.route_id, route.direction_id, !isSubway);
  const { data: arrivals } = useArrivals(route.stop_id, route.route_id, route.direction_id);
  const [alertsOpen, setAlertsOpen] = useState(false);
  const { direction, text } = splitHeadsign(route.headsign);

  let status = '';
  if (isSubway) {
    status = 'The TTC does not publish where subway trains are, so only the line is shown.';
  } else if (live) {
    status = `${live.vehicles.length} ${VEHICLE_NAMES[route.mode]} on the map · updated ${clockLabel(live.now)}`;
  }

  return (
    <View style={styles.screen}>
      <View style={styles.map}>
        <RouteMapView route={route} />
      </View>
      <View
        style={[
          styles.panel,
          { backgroundColor: theme.card, borderColor: theme.separator },
          tabBar > 0 && { paddingBottom: tabBar + Spacing.three },
        ]}>
        <View style={styles.header}>
          <RouteChip name={route.short_name} color={route.color} mode={route.mode} />
          <View style={styles.titles}>
            <Text style={[styles.title, { color: theme.text }]} numberOfLines={1}>
              {text}
            </Text>
            <Text style={[styles.detail, { color: theme.textSecondary }]} numberOfLines={1}>
              {[direction && `${direction}bound`, route.stop_name].filter(Boolean).join(' · ')}
            </Text>
          </View>
          <StarButton on={isFavourite(route)} onPress={() => toggle(route)} />
        </View>
        <ArrivalTimes stopId={route.stop_id} routeId={route.route_id} directionId={route.direction_id} />
        <AlertNotice alerts={arrivals?.alerts} open={alertsOpen} onToggle={() => setAlertsOpen(!alertsOpen)} />
        {status ? <Text style={[styles.status, { color: theme.textSecondary }]}>{status}</Text> : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1 },
  map: { flex: 1 },
  panel: {
    gap: Spacing.two,
    padding: Spacing.four,
    paddingBottom: Spacing.five,
    borderTopLeftRadius: Radius.card,
    borderTopRightRadius: Radius.card,
    borderTopWidth: StyleSheet.hairlineWidth,
  },
  header: { flexDirection: 'row', alignItems: 'center', gap: Spacing.three },
  titles: { flex: 1, minWidth: 0, gap: 2 },
  title: { fontSize: 16, fontWeight: '600' },
  detail: { fontSize: 13 },
  status: { fontSize: 12 },
});
