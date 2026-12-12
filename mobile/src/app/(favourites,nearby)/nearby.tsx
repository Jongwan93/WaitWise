import { Stack } from 'expo-router';

import { Nearby } from '@/screens/nearby';

export default function NearbyScreen() {
  return (
    <>
      <Stack.Screen options={{ title: 'Nearby' }} />
      <Nearby />
    </>
  );
}
