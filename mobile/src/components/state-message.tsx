import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';

import { Spacing } from '@/constants/theme';
import { useTheme } from '@/hooks/use-theme';

type Props = {
  title?: string;
  message?: string;
  loading?: boolean;
  action?: { label: string; onPress: () => void };
};

/** Centered loading, empty or error message with an optional action. */
export function StateMessage({ title, message, loading, action }: Props) {
  const theme = useTheme();
  return (
    <View style={styles.box}>
      {loading ? <ActivityIndicator /> : null}
      {title ? <Text style={[styles.title, { color: theme.text }]}>{title}</Text> : null}
      {message ? <Text style={[styles.message, { color: theme.textSecondary }]}>{message}</Text> : null}
      {action ? (
        <Pressable
          onPress={action.onPress}
          style={({ pressed }) => [styles.button, { backgroundColor: theme.accent }, pressed && styles.pressed]}>
          <Text style={styles.buttonText}>{action.label}</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  box: { alignItems: 'center', gap: Spacing.two, padding: Spacing.five, paddingTop: 64 },
  title: { fontSize: 18, fontWeight: '600', textAlign: 'center' },
  message: { fontSize: 15, textAlign: 'center', maxWidth: 320 },
  button: { marginTop: Spacing.two, paddingHorizontal: Spacing.four, paddingVertical: 10, borderRadius: 10 },
  buttonText: { color: '#fff', fontSize: 15, fontWeight: '600' },
  pressed: { opacity: 0.7 },
});
