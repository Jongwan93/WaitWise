import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { DarkTheme, DefaultTheme, ThemeProvider } from 'expo-router';
import { NativeTabs } from 'expo-router/native-tabs';

import { FavouritesProvider } from '@/hooks/use-favourites';
import { useColorScheme } from '@/hooks/use-color-scheme';
import { useTheme } from '@/hooks/use-theme';

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 2 } },
});

export default function RootLayout() {
  const scheme = useColorScheme();
  const theme = useTheme();
  return (
    <QueryClientProvider client={queryClient}>
      <FavouritesProvider>
        <ThemeProvider value={scheme === 'dark' ? DarkTheme : DefaultTheme}>
          <NativeTabs tintColor={theme.accent}>
            <NativeTabs.Trigger name="(favourites)">
              <NativeTabs.Trigger.Icon sf={{ default: 'star', selected: 'star.fill' }} md="star" />
              <NativeTabs.Trigger.Label>Favourites</NativeTabs.Trigger.Label>
            </NativeTabs.Trigger>
            <NativeTabs.Trigger name="(nearby)">
              <NativeTabs.Trigger.Icon
                sf={{ default: 'location', selected: 'location.fill' }}
                md="near_me"
              />
              <NativeTabs.Trigger.Label>Nearby</NativeTabs.Trigger.Label>
            </NativeTabs.Trigger>
          </NativeTabs>
        </ThemeProvider>
      </FavouritesProvider>
    </QueryClientProvider>
  );
}
