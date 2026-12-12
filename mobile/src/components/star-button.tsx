import { Pressable, StyleSheet, Text } from 'react-native';

import { useTheme } from '@/hooks/use-theme';

export function StarButton({ on, onPress }: { on: boolean; onPress: () => void }) {
  const theme = useTheme();
  return (
    <Pressable
      onPress={onPress}
      hitSlop={12}
      accessibilityRole="button"
      accessibilityLabel={on ? 'Remove from favourites' : 'Add to favourites'}
      style={({ pressed }) => pressed && styles.pressed}>
      <Text style={[styles.star, { color: on ? theme.star : theme.starOff }]}>{on ? '★' : '☆'}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  star: { fontSize: 26, lineHeight: 30 },
  pressed: { opacity: 0.5 },
});
