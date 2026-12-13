// Order favourites for right now: the ones usually opened at this time of day
// first, then the nearest. The 8 AM bus to work comes up in the morning and the
// 6 PM one home in the evening, without the user sorting anything.

/** One time a favourite was opened. */
export type Open = { key: string; at: number }; // at: epoch seconds

export type Point = { lat: number; lon: number };

/** Opens within this many minutes of the time now (on the same kind of day) count. */
export const WINDOW_MINUTES = 90;
/** Stops closer together than about this are treated as equally near. */
export const DISTANCE_STEP_M = 200;
/** Opens older than this are forgotten. */
export const HISTORY_DAYS = 60;

const TORONTO = 'America/Toronto';

/** Minutes since midnight and whether it is a weekend, Toronto time. */
function localTime(epoch: number) {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: TORONTO,
    weekday: 'short',
    hour: 'numeric',
    minute: 'numeric',
    hourCycle: 'h23',
  }).formatToParts(new Date(epoch * 1000));
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? '';
  return {
    minutes: Number(get('hour')) * 60 + Number(get('minute')),
    weekend: get('weekday') === 'Sat' || get('weekday') === 'Sun',
  };
}

/**
 * How much each favourite is used around this time: every open on the same kind
 * of day (weekday or weekend) within WINDOW_MINUTES counts, the closer in time
 * the more (1 at the same minute, 0 at the edge of the window).
 */
export function usageNow(opens: Open[], now: number): Map<string, number> {
  const here = localTime(now);
  const scores = new Map<string, number>();
  for (const open of opens) {
    if (open.at > now || now - open.at > HISTORY_DAYS * 86400) continue;
    const then = localTime(open.at);
    if (then.weekend !== here.weekend) continue;
    const apart = Math.abs(then.minutes - here.minutes);
    const minutes = Math.min(apart, 1440 - apart); // 23:50 and 00:10 are 20 minutes apart
    if (minutes > WINDOW_MINUTES) continue;
    scores.set(open.key, (scores.get(open.key) ?? 0) + 1 - minutes / WINDOW_MINUTES);
  }
  return scores;
}

export function distanceM(a: Point, b: Point) {
  const rad = Math.PI / 180;
  const dLat = (b.lat - a.lat) * rad;
  const dLon = (b.lon - a.lon) * rad;
  const h =
    Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(dLon / 2) ** 2;
  return 2 * 6_371_000 * Math.asin(Math.sqrt(h));
}

type Options = {
  /** Where the user is, if known. */
  position?: Point | null;
  /** Where each favourite's stop is, by key, as far as known. */
  stops?: Map<string, Point>;
  opens: Open[];
  now: number;
};

/**
 * Favourites in the order to show now: most used around this time first, then
 * nearest, then in the order they were saved. Usage is rounded to whole opens,
 * so one stray tap does not reorder favourites that are used about as often, and
 * distance to DISTANCE_STEP_M, so GPS jitter does not swap stops across a street.
 */
export function orderForNow<T>(items: T[], keyOf: (item: T) => string, options: Options): T[] {
  const usage = usageNow(options.opens, options.now);
  const distance = (key: string) => {
    const stop = options.stops?.get(key);
    return options.position && stop
      ? Math.round(distanceM(options.position, stop) / DISTANCE_STEP_M)
      : Infinity;
  };
  return items
    .map((item, index) => {
      const key = keyOf(item);
      return { item, index, usage: Math.round(usage.get(key) ?? 0), distance: distance(key) };
    })
    .sort((a, b) => b.usage - a.usage || a.distance - b.distance || a.index - b.index)
    .map((x) => x.item);
}

/** Keep the history short: drop old opens and keep at most `max`. */
export function trimOpens(opens: Open[], now: number, max = 1000): Open[] {
  return opens.filter((o) => now - o.at <= HISTORY_DAYS * 86400).slice(-max);
}
