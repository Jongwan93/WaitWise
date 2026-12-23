import type { Favourite, FavouriteOrder } from '@/hooks/use-favourites';
import type { Open } from '@/lib/smart-order';

export type WidgetState = { favourites: Favourite[]; opens: Open[]; order: FavouriteOrder };

/** Give the home screen widget what it needs. Only iOS has one so far (widget.ios.ts). */
export function updateWidget(_state: WidgetState) {}
