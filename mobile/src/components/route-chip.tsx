import { StyleSheet, Text, View } from 'react-native';

import { ModeColors, Radius } from '@/constants/theme';
import type { Mode } from '@/lib/api';

export function routeColor(color: string | null | undefined, mode: Mode) {
  return color ? `#${color}` : ModeColors[mode] ?? ModeColors.other;
}

/** Route number on the route's colour, e.g. a red "504". */
export function RouteChip({ name, color, mode }: { name: string; color?: string; mode: Mode }) {
  const background = routeColor(color, mode);
  const textColor = mode === 'subway' && background.toLowerCase() !== '#008000' ? '#000' : '#fff';
  return (
    <View style={[styles.chip, { backgroundColor: background }]}>
      <Text style={[styles.text, { color: textColor }]}>{name}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  chip: {
    minWidth: 44,
    paddingHorizontal: 6,
    paddingVertical: 3,
    borderRadius: Radius.small,
    alignItems: 'center',
  },
  text: {
    fontSize: 15,
    fontWeight: '700',
    fontVariant: ['tabular-nums'],
  },
});
