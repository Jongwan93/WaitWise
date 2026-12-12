import { Pressable, StyleSheet, View, type ViewProps } from 'react-native';

import { Radius, Spacing } from '@/constants/theme';
import { useTheme } from '@/hooks/use-theme';

type Props = ViewProps & { onPress?: () => void };

/** Rounded row on the card colour; pressable when onPress is given. */
export function Card({ onPress, style, children, ...rest }: Props) {
  const theme = useTheme();
  const base = [styles.card, { backgroundColor: theme.card }, style];
  if (!onPress) {
    return (
      <View style={base} {...rest}>
        {children}
      </View>
    );
  }
  return (
    <Pressable onPress={onPress} style={({ pressed }) => [base, pressed && styles.pressed]} {...rest}>
      {children}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  card: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.three,
    padding: Spacing.four,
    borderRadius: Radius.card,
  },
  pressed: { opacity: 0.7 },
});
