import { Stack, useLocalSearchParams } from 'expo-router';

import { PlaceRoutes } from '@/screens/place';

export default function PlaceScreen() {
  const { id, name } = useLocalSearchParams<{ id: string; name?: string }>();
  return (
    <>
      <Stack.Screen options={{ title: name ?? 'Routes' }} />
      <PlaceRoutes placeId={id} />
    </>
  );
}
