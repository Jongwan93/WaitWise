import * as WebBrowser from 'expo-web-browser';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { Radius, Spacing } from '@/constants/theme';
import { useTheme } from '@/hooks/use-theme';
import type { AlertLevel, ServiceAlert } from '@/lib/api';
import { dayClockLabel } from '@/lib/format';

const ICONS: Record<AlertLevel, string> = { severe: '⛔', warning: '⚠️', info: 'ℹ️', access: '♿' };

type Props = { alerts: ServiceAlert[] | undefined; open: boolean; onToggle: () => void };

/**
 * TTC service alerts for a route or station: the most serious one on a line,
 * every one in full when tapped.
 */
export function AlertNotice({ alerts, open, onToggle }: Props) {
  const theme = useTheme();
  if (!alerts?.length) return null;
  const colors: Record<AlertLevel, string> = {
    severe: theme.late,
    warning: theme.warning,
    info: theme.textSecondary,
    access: theme.early,
  };
  const [first] = alerts;

  return (
    <Pressable
      onPress={onToggle}
      accessibilityRole="button"
      accessibilityState={{ expanded: open }}
      accessibilityLabel={`${alerts.length} service ${alerts.length > 1 ? 'alerts' : 'alert'}: ${first.title}`}
      style={styles.notice}>
      <View style={styles.line}>
        <Text style={styles.icon}>{ICONS[first.level]}</Text>
        <Text style={[styles.title, { color: colors[first.level] }]} numberOfLines={open ? undefined : 1}>
          {first.title}
        </Text>
        {alerts.length > 1 && !open ? (
          <Text style={[styles.more, { color: theme.textSecondary }]}>+{alerts.length - 1}</Text>
        ) : null}
      </View>
      {open
        ? alerts.map((a, i) => (
            <View
              key={a.id}
              style={[styles.item, { borderColor: colors[a.level], backgroundColor: theme.background }]}>
              {i > 0 ? (
                <Text style={[styles.itemTitle, { color: colors[a.level] }]}>
                  {ICONS[a.level]} {a.title}
                </Text>
              ) : null}
              {a.end ? (
                <Text style={[styles.small, { color: theme.textSecondary }]}>Until {dayClockLabel(a.end)}</Text>
              ) : null}
              {a.description ? (
                <Text style={[styles.text, { color: theme.text }]}>{a.description}</Text>
              ) : null}
              {a.url ? (
                <Text
                  style={[styles.text, { color: theme.accent }]}
                  accessibilityRole="link"
                  onPress={() => WebBrowser.openBrowserAsync(a.url!)}>
                  Details ↗
                </Text>
              ) : null}
            </View>
          ))
        : null}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  notice: { gap: Spacing.one, alignSelf: 'stretch', minWidth: 0 },
  line: { flexDirection: 'row', alignItems: 'baseline', gap: 6 },
  icon: { fontSize: 13 },
  title: { flex: 1, minWidth: 0, fontSize: 13, fontWeight: '600' },
  more: { fontSize: 13 },
  item: {
    gap: 4,
    paddingVertical: 6,
    paddingHorizontal: Spacing.two,
    borderLeftWidth: 3,
    borderTopRightRadius: Radius.small,
    borderBottomRightRadius: Radius.small,
  },
  itemTitle: { fontSize: 13, fontWeight: '600' },
  small: { fontSize: 12 },
  text: { fontSize: 13, lineHeight: 18 },
});
