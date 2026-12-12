import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';

import { useArrivals } from '@/hooks/use-arrivals';
import { useTheme } from '@/hooks/use-theme';
import { delayStatus, minutesLabel } from '@/lib/format';

type Props = { stopId: string; routeId: string; directionId: number; limit?: number };

/** Next arrivals for one route at one stop, refreshed every 20 seconds. */
export function ArrivalTimes({ stopId, routeId, directionId, limit = 3 }: Props) {
  const theme = useTheme();
  const { data, error } = useArrivals(stopId, routeId, directionId, limit);

  if (data === undefined) {
    if (error) return <Text style={[styles.note, { color: theme.late }]}>Not available</Text>;
    return <ActivityIndicator size="small" style={styles.spinner} />;
  }
  if (!data.arrivals.length) {
    return (
      <Text style={[styles.note, { color: theme.textSecondary }]}>
        No arrivals in the next 2 hours
      </Text>
    );
  }

  const colors = {
    late: theme.late,
    early: theme.early,
    onTime: theme.onTime,
    timetable: theme.textSecondary,
    unknown: theme.textSecondary,
  };
  return (
    <View style={styles.row}>
      {data.arrivals.map((a) => {
        const delay = delayStatus(a);
        return (
          <View key={`${a.trip_id}-${a.arrival}`} style={styles.item}>
            <Text style={[styles.minutes, { color: theme.text }]}>
              {minutesLabel(a.arrival, data.now)}
            </Text>
            {delay.label ? (
              <Text style={[styles.delay, { color: colors[delay.status] }]}>{delay.label}</Text>
            ) : null}
          </View>
        );
      })}
      {error ? <Text style={[styles.note, { color: theme.late }]}>· not updated</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'baseline', columnGap: 14, rowGap: 2 },
  item: { flexDirection: 'row', alignItems: 'baseline', gap: 4 },
  minutes: { fontSize: 17, fontWeight: '700', fontVariant: ['tabular-nums'] },
  delay: { fontSize: 13, fontWeight: '500' },
  note: { fontSize: 13 },
  spinner: { alignSelf: 'flex-start' },
});
