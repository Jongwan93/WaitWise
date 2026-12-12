import { StyleSheet, Text, View } from 'react-native';

import { ModeColors } from '@/constants/theme';
import type { Mode } from '@/lib/api';

const LABELS: Record<Mode, string> = {
  subway: 'Subway',
  streetcar: 'Streetcar',
  bus: 'Bus',
  other: 'Other',
};

export function ModeBadges({ modes }: { modes: Mode[] }) {
  return (
    <View style={styles.row}>
      {modes.map((mode) => (
        <View key={mode} style={[styles.badge, { backgroundColor: ModeColors[mode] }]}>
          <Text style={[styles.text, { color: mode === 'subway' ? '#000' : '#fff' }]}>
            {LABELS[mode]}
          </Text>
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', gap: 4 },
  badge: { paddingHorizontal: 5, paddingVertical: 1, borderRadius: 3 },
  text: { fontSize: 11, fontWeight: '600' },
});
