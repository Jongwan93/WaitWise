import { Stack } from 'expo-router';

import { Favourites } from '@/screens/favourites';

export default function FavouritesScreen() {
  return (
    <>
      <Stack.Screen options={{ title: 'Favourites' }} />
      <Favourites />
    </>
  );
}
