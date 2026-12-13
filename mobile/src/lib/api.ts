// Client for the WaitWise API (src/api/app.py in the repo root).
// All times are epoch seconds.

export const API_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://35.229.114.38:8000';

export type Mode = 'subway' | 'streetcar' | 'bus' | 'other';

export type Place = {
  id: string;
  name: string;
  lat: number;
  lon: number;
  distance_m: number;
  modes: Mode[];
  routes: string[];
  /** Which way the routes go from this stop, largest group first; empty for a station. */
  directions?: { direction: 'North' | 'South' | 'East' | 'West'; routes: string[] }[];
};

export type PlaceRoute = {
  stop_id: string;
  stop_name: string;
  route_id: string;
  short_name: string;
  long_name: string;
  route_type: number;
  color: string;
  direction_id: number;
  headsign: string;
  mode: Mode;
  /** Next vehicle due within the hour. Missing from older servers: treat as running. */
  running?: boolean;
  /** Next arrival (epoch) in the next 2 hours, or null. */
  next_arrival?: number | null;
  /** Service alerts about this route, anywhere along it. */
  alerts?: ServiceAlert[];
};

/** How an alert is shown, most serious first: no service, changed service, other, accessibility. */
export type AlertLevel = 'severe' | 'warning' | 'info' | 'access';

/** A TTC service alert active now. */
export type ServiceAlert = {
  id: string;
  effect: string; // e.g. "no_service", "detour", "accessibility_issue"
  cause: string;
  level: AlertLevel;
  title: string;
  description: string | null;
  url: string | null;
  routes: string[];
  start: number | null;
  end: number | null;
};

export type Stop = {
  stop_id: string;
  name: string;
  lat: number;
  lon: number;
  parent_station: string | null;
};

export type Arrival = {
  trip_id: string;
  route_id: string;
  mode: Mode;
  direction_id: number;
  headsign: string;
  arrival: number;
  scheduled: number | null;
  delay_seconds: number | null; // null when unknown, always null for the subway
  vehicle_id: string | null;
  source: 'live' | 'schedule';
};

/** alerts: for the route and the station; missing from older servers. */
export type Arrivals = { stop: Stop; now: number; arrivals: Arrival[]; alerts?: ServiceAlert[] };

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
    this.name = 'ApiError';
  }
}

async function get<T>(path: string): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`);
  } catch {
    throw new ApiError('Cannot reach the WaitWise server', 0);
  }
  if (!response.ok) {
    throw new ApiError(`Server error ${response.status}`, response.status);
  }
  return response.json() as Promise<T>;
}

export function getNearby(lat: number, lon: number, radius = 500) {
  return get<{ places: Place[] }>(
    `/api/places/nearby?lat=${lat.toFixed(6)}&lon=${lon.toFixed(6)}&radius=${radius}&limit=25`
  ).then((r) => r.places);
}

export function getPlaceRoutes(placeId: string) {
  // place_alerts: about the station or stop itself (an elevator out of service, ...)
  return get<{ place: Stop; routes: PlaceRoute[]; place_alerts?: ServiceAlert[] }>(
    `/api/places/${encodeURIComponent(placeId)}/routes`
  );
}

export function getArrivals(stopId: string, routeId: string, directionId: number, limit = 3) {
  return get<Arrivals>(
    `/api/stops/${encodeURIComponent(stopId)}/arrivals` +
      `?route=${encodeURIComponent(routeId)}&direction=${directionId}&limit=${limit}`
  );
}

export type RouteShape = { shape_id: string; trips: number; points: [number, number][] };

export type RouteMap = {
  route_id: string;
  short_name: string;
  long_name: string;
  mode: Mode;
  color: string | null;
  direction_id: number;
  shapes: RouteShape[];
};

export type Vehicle = {
  vehicle_id: string;
  trip_id: string;
  route_id: string;
  lat: number;
  lon: number;
  bearing: number | null;
  speed_kmh: number | null;
  timestamp: number;
  direction_id: number;
  headsign: string;
  near_stop: { stop_id: string; name: string; distance_m: number } | null;
  age_seconds: number;
};

export function getRouteMap(routeId: string, directionId: number) {
  return get<RouteMap>(`/api/routes/${encodeURIComponent(routeId)}?direction=${directionId}`);
}

export function getVehicles(routeId: string, directionId: number) {
  return get<{ now: number; vehicles: Vehicle[] }>(
    `/api/routes/${encodeURIComponent(routeId)}/vehicles?direction=${directionId}`
  );
}

/** The dashboard's map alone with this route selected (used for the web map). */
export function dashboardUrl(stopId: string, routeId: string, directionId: number) {
  return `${API_URL}/#stop=${encodeURIComponent(stopId)}&route=${encodeURIComponent(routeId)}&dir=${directionId}&embed=1`;
}
