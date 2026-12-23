import { Stack } from 'expo-router';

import { useTheme } from '@/hooks/use-theme';

// A route opened from the widget gets the tab's first screen under it, to go back to
export const unstable_settings = {
  anchor: 'index',
  nearby: { anchor: 'nearby' },
};

// One stack per tab; both tabs can open the same place and route screens.
// Each screen sets its own title.
export default function TabStackLayout() {
  const theme = useTheme();

  return (
    <Stack
      screenOptions={{
        headerLargeTitleEnabled: true,
        headerTransparent: false,
        headerShadowVisible: false,
        headerLargeTitleShadowVisible: false,
        headerStyle: { backgroundColor: theme.background },
        headerTitleStyle: { color: theme.text },
        headerBackButtonDisplayMode: 'minimal',
        contentStyle: { backgroundColor: theme.background },
      }}>
      <Stack.Screen name="place/[id]" options={{ headerLargeTitleEnabled: false }} />
      <Stack.Screen name="route/[id]" options={{ headerLargeTitleEnabled: false }} />
    </Stack>
  );
}
