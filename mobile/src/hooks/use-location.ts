import { useQuery } from '@tanstack/react-query';
import * as Location from 'expo-location';

// Used when location is not shared: Union Station
export const DEFAULT_POINT = { lat: 43.6453, lon: -79.3806, label: 'Union Station' };

export type Point = { lat: number; lon: number; label: string };

type Result = { status: 'ready' | 'denied'; point: Point };

async function findPosition(): Promise<Result> {
  try {
    const { granted } = await Location.requestForegroundPermissionsAsync();
    if (!granted) return { status: 'denied', point: DEFAULT_POINT };
    const position = await Location.getCurrentPositionAsync({
      accuracy: Location.Accuracy.Balanced,
    });
    return {
      status: 'ready',
      point: { lat: position.coords.latitude, lon: position.coords.longitude, label: 'You' },
    };
  } catch {
    return { status: 'denied', point: DEFAULT_POINT };
  }
}

/** The user's position, or Union Station if they do not share it. */
export function useLocation() {
  const { data, isFetching, refetch } = useQuery({
    queryKey: ['location'],
    queryFn: findPosition,
    staleTime: 60_000,
    retry: false,
  });
  const locate = () => {
    refetch();
  };
  if (data === undefined || (isFetching && data.status === 'denied')) {
    return { status: 'locating' as const, locate };
  }
  return { ...data, locate };
}

/**
 * The user's position only if they already allowed it (for ordering favourites);
 * never asks. null when not allowed or not found.
 */
async function knownPosition(): Promise<{ lat: number; lon: number } | null> {
  try {
    const { granted } = await Location.getForegroundPermissionsAsync();
    if (!granted) return null;
    const position =
      (await Location.getLastKnownPositionAsync({ maxAge: 5 * 60_000 })) ??
      (await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced }));
    return { lat: position.coords.latitude, lon: position.coords.longitude };
  } catch {
    return null;
  }
}

export function useKnownPosition() {
  const { data } = useQuery({
    queryKey: ['known-position'],
    queryFn: knownPosition,
    staleTime: 5 * 60_000,
    retry: false,
  });
  return data ?? null;
}
