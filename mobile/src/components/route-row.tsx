import { StyleSheet, Text, View } from 'react-native';

import { ArrivalTimes } from '@/components/arrival-times';
import { Card } from '@/components/card';
import { RouteChip } from '@/components/route-chip';
import { StarButton } from '@/components/star-button';
import { type Favourite, useFavourites } from '@/hooks/use-favourites';
import { useTheme } from '@/hooks/use-theme';
import { splitHeadsign } from '@/lib/headsign';

type Props = { route: Favourite; showStop?: boolean; onPress?: () => void };

/** One route at one stop: chip, where it goes, next arrivals and a star. */
export function RouteRow({ route, showStop = true, onPress }: Props) {
  const theme = useTheme();
  const { isFavourite, toggle } = useFavourites();
  const { direction, text } = splitHeadsign(route.headsign);
  const detail = [direction && `${direction}bound`, showStop && route.stop_name]
    .filter(Boolean)
    .join(' · ');

  return (
    <Card onPress={onPress}>
      <RouteChip name={route.short_name} color={route.color} mode={route.mode} />
      <View style={styles.body}>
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
});
