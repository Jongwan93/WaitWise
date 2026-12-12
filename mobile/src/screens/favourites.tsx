import { useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { FlatList, RefreshControl, StyleSheet } from 'react-native';

import { RouteRow } from '@/components/route-row';
import { StateMessage } from '@/components/state-message';
import { MaxContentWidth, Spacing } from '@/constants/theme';
import { favouriteKey, useFavourites } from '@/hooks/use-favourites';

export function Favourites() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { favourites, loaded } = useFavourites();
  const [refreshing, setRefreshing] = useState(false);

  const refresh = async () => {
    setRefreshing(true);
    await queryClient.refetchQueries({ queryKey: ['arrivals'] });
    setRefreshing(false);
  };

  // Wait for saved favourites before deciding the list is empty
  if (!loaded) return <StateMessage loading />;

  return (
    <FlatList
      data={favourites}
      keyExtractor={favouriteKey}
      renderItem={({ item }) => <RouteRow route={item} />}
      contentInsetAdjustmentBehavior="automatic"
      contentContainerStyle={styles.list}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={refresh} />}
      ListEmptyComponent={
        <StateMessage
          title="No favourites yet"
          message="Find a stop near you and tap ☆ next to the routes you ride every day."
          action={{ label: 'Find stops nearby', onPress: () => router.navigate('/nearby') }}
        />
      }
    />
  );
}

const styles = StyleSheet.create({
  list: {
    gap: Spacing.two,
    padding: Spacing.four,
    width: '100%',
    maxWidth: MaxContentWidth,
    alignSelf: 'center',
  },
});
