import AsyncStorage from '@react-native-async-storage/async-storage';
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';

import type { Mode } from '@/lib/api';

// A favourite is one route, in one direction, at one boarding stop
export type Favourite = {
  stop_id: string;
  stop_name: string;
  route_id: string;
  short_name: string;
  direction_id: number;
  headsign: string;
  mode: Mode;
  color: string;
};

const STORAGE_KEY = 'waitwise.favourites.v1';

export function favouriteKey(f: Pick<Favourite, 'stop_id' | 'route_id' | 'direction_id'>) {
  return `${f.stop_id}|${f.route_id}|${f.direction_id}`;
}

type FavouritesContext = {
  favourites: Favourite[];
  loaded: boolean;
  isFavourite: (f: Favourite) => boolean;
  toggle: (f: Favourite) => void;
};

const Context = createContext<FavouritesContext | null>(null);

export function FavouritesProvider({ children }: { children: React.ReactNode }) {
  const [favourites, setFavourites] = useState<Favourite[]>([]);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    AsyncStorage.getItem(STORAGE_KEY)
      .then((text) => setFavourites(text ? JSON.parse(text) : []))
      .catch(() => setFavourites([]))
      .finally(() => setLoaded(true));
  }, []);

  const toggle = useCallback((f: Favourite) => {
    setFavourites((current) => {
      const key = favouriteKey(f);
      const next = current.some((x) => favouriteKey(x) === key)
        ? current.filter((x) => favouriteKey(x) !== key)
        : [...current, f];
      AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(next)).catch(() => {});
      return next;
    });
  }, []);

  const value = useMemo(() => {
    const keys = new Set(favourites.map(favouriteKey));
    return { favourites, loaded, toggle, isFavourite: (f: Favourite) => keys.has(favouriteKey(f)) };
  }, [favourites, loaded, toggle]);

  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useFavourites() {
  const value = useContext(Context);
  if (!value) throw new Error('useFavourites must be used inside FavouritesProvider');
  return value;
}
