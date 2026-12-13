import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { SectionList, StyleSheet, Text, View } from 'react-native';

import { AlertNotice } from '@/components/alert-notice';
import { Card } from '@/components/card';
import { RouteRow } from '@/components/route-row';
import { StateMessage } from '@/components/state-message';
import { MaxContentWidth, Spacing } from '@/constants/theme';
import { favouriteKey, type Favourite } from '@/hooks/use-favourites';
import { useTheme } from '@/hooks/use-theme';
import { getPlaceRoutes } from '@/lib/api';

/**
 * Every route and direction at a station or stop, with live arrivals and stars.
 * Routes running now come first; the rest (night routes, rush-hour expresses, ...)
 * are greyed out below. Alerts about the station itself (an elevator out of service)
 * are on top.
 */
export function PlaceRoutes({ placeId }: { placeId: string }) {
  const theme = useTheme();
  const [alertsOpen, setAlertsOpen] = useState(false);
  const { data, error, refetch } = useQuery({
    queryKey: ['place', placeId],
    queryFn: () => getPlaceRoutes(placeId),
    staleTime: 60 * 1000, // which routes run now changes through the day
    refetchInterval: 60 * 1000,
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

  const toFavourite = (r: (typeof data.routes)[number]): Favourite => ({
    stop_id: r.stop_id,
    stop_name: r.stop_name,
    route_id: r.route_id,
    short_name: r.short_name,
    direction_id: r.direction_id,
    headsign: r.headsign,
    mode: r.mode,
    color: r.color,
  });
  const running = data.routes.filter((r) => r.running !== false).map(toFavourite);
  const off = data.routes.filter((r) => r.running === false).map(toFavourite);
  const sections = [
    { key: 'running', title: '', off: false, data: running },
    {
      key: 'off',
      title: running.length ? 'Not running now' : 'Nothing running here now',
      off: true,
      data: off,
    },
  ].filter((s) => s.data.length);
  // A station has several platforms; name them. A single stop does not need it.
  const showStop = new Set(data.routes.map((r) => r.stop_id)).size > 1;

  return (
    <SectionList
      sections={sections}
      keyExtractor={favouriteKey}
      renderItem={({ item, section }) => <RouteRow route={item} showStop={showStop} off={section.off} />}
      renderSectionHeader={({ section }) =>
        section.title ? (
          <Text style={[styles.heading, { color: theme.textSecondary }]}>{section.title}</Text>
        ) : null
      }
      ListHeaderComponent={
        data.place_alerts?.length ? (
          <Card>
            <View style={styles.alerts}>
              <AlertNotice
                alerts={data.place_alerts}
                open={alertsOpen}
                onToggle={() => setAlertsOpen(!alertsOpen)}
              />
            </View>
          </Card>
        ) : undefined
      }
      stickySectionHeadersEnabled={false}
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
  heading: { fontSize: 13, fontWeight: '600', marginTop: Spacing.three },
  alerts: { flex: 1, minWidth: 0 },
});
