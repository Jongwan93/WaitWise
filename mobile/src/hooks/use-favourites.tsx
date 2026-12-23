import AsyncStorage from '@react-native-async-storage/async-storage';
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';

import type { Mode } from '@/lib/api';
import { type Open, trimOpens } from '@/lib/smart-order';
import { updateWidget } from '@/lib/widget';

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
// When each route was opened, to put the usual one for the time of day first
const OPENS_KEY = 'waitwise.opens.v1';
// 'now' (default): ordered for the time of day and place; 'saved': as starred
const ORDER_KEY = 'waitwise.favouriteOrder.v1';

export type FavouriteOrder = 'now' | 'saved';

const nowEpoch = () => Math.floor(Date.now() / 1000);

export function favouriteKey(f: Pick<Favourite, 'stop_id' | 'route_id' | 'direction_id'>) {
  return `${f.stop_id}|${f.route_id}|${f.direction_id}`;
}

type FavouritesContext = {
  favourites: Favourite[];
  loaded: boolean;
  isFavourite: (f: Favourite) => boolean;
  toggle: (f: Favourite) => void;
  opens: Open[];
  /** Note that a route was opened (any route; only favourites are ordered by it). */
  recordOpen: (f: Pick<Favourite, 'stop_id' | 'route_id' | 'direction_id'>) => void;
  order: FavouriteOrder;
  setOrder: (order: FavouriteOrder) => void;
};

const Context = createContext<FavouritesContext | null>(null);

export function FavouritesProvider({ children }: { children: React.ReactNode }) {
  const [favourites, setFavourites] = useState<Favourite[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [opens, setOpens] = useState<Open[]>([]);
  const [order, setOrderState] = useState<FavouriteOrder>('now');

  useEffect(() => {
    AsyncStorage.multiGet([STORAGE_KEY, OPENS_KEY, ORDER_KEY])
      .then(([[, favs], [, opened], [, savedOrder]]) => {
        setFavourites(favs ? JSON.parse(favs) : []);
        setOpens(opened ? trimOpens(JSON.parse(opened), nowEpoch()) : []);
        if (savedOrder === 'saved') setOrderState('saved');
      })
      .catch(() => setFavourites([]))
      .finally(() => setLoaded(true));
  }, []);

  useEffect(() => {
    if (loaded) updateWidget({ favourites, opens, order });
  }, [loaded, favourites, opens, order]);

  const recordOpen = useCallback((f: Pick<Favourite, 'stop_id' | 'route_id' | 'direction_id'>) => {
    setOpens((current) => {
      const next = trimOpens([...current, { key: favouriteKey(f), at: nowEpoch() }], nowEpoch());
      AsyncStorage.setItem(OPENS_KEY, JSON.stringify(next)).catch(() => {});
      return next;
    });
  }, []);

  const setOrder = useCallback((next: FavouriteOrder) => {
    setOrderState(next);
    AsyncStorage.setItem(ORDER_KEY, next).catch(() => {});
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
    return {
      favourites,
      loaded,
      toggle,
      isFavourite: (f: Favourite) => keys.has(favouriteKey(f)),
      opens,
      recordOpen,
      order,
      setOrder,
    };
  }, [favourites, loaded, toggle, opens, recordOpen, order, setOrder]);

  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useFavourites() {
  const value = useContext(Context);
  if (!value) throw new Error('useFavourites must be used inside FavouritesProvider');
  return value;
}
