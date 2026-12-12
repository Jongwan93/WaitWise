import { useMemo } from 'react';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import MapView, { Marker, Polyline } from 'react-native-maps';

import { routeColor } from '@/components/route-chip';
import { useArrivals } from '@/hooks/use-arrivals';
import type { Favourite } from '@/hooks/use-favourites';
import { useRouteMap, useVehicles } from '@/hooks/use-route-map';

type Props = { route: Favourite };

type Coordinate = { latitude: number; longitude: number };

/** Region that shows every coordinate, with a little margin. */
function regionFor(coords: Coordinate[]) {
  const lats = coords.map((c) => c.latitude);
  const lons = coords.map((c) => c.longitude);
  const [minLat, maxLat, minLon, maxLon] = [
    Math.min(...lats),
    Math.max(...lats),
    Math.min(...lons),
    Math.max(...lons),
  ];
  return {
    latitude: (minLat + maxLat) / 2,
    longitude: (minLon + maxLon) / 2,
    latitudeDelta: (maxLat - minLat) * 1.25 + 0.005,
    longitudeDelta: (maxLon - minLon) * 1.25 + 0.005,
  };
}

/** The route's line, the boarding stop and the live vehicles on a native map. */
export function RouteMapView({ route }: Props) {
  const { data: map } = useRouteMap(route.route_id, route.direction_id);
  const { data: live } = useVehicles(route.route_id, route.direction_id, route.mode !== 'subway');
  const { data: arrivals } = useArrivals(route.stop_id, route.route_id, route.direction_id);
  const color = routeColor(map?.color ?? route.color, route.mode);

  const lines = useMemo(
    () =>
      map?.shapes.map((s) => s.points.map(([latitude, longitude]) => ({ latitude, longitude }))) ?? [],
    [map]
  );

  if (!map) return <ActivityIndicator style={styles.loading} />;
  const all = lines.flat();
  const stop = arrivals?.stop;
  const initialRegion = all.length
    ? regionFor(all)
    : stop
      ? { latitude: stop.lat, longitude: stop.lon, latitudeDelta: 0.03, longitudeDelta: 0.03 }
      : undefined;

  return (
    <MapView style={StyleSheet.absoluteFill} initialRegion={initialRegion} showsUserLocation>
      {lines.map((coordinates, i) => (
        <Polyline key={map.shapes[i].shape_id} coordinates={coordinates} strokeColor={color} strokeWidth={5} />
      ))}
      {stop ? (
        <Marker
          coordinate={{ latitude: stop.lat, longitude: stop.lon }}
          anchor={{ x: 0.5, y: 0.5 }}
          title={stop.name}>
          <View style={styles.stop} />
        </Marker>
      ) : null}
      {live?.vehicles.map((v) => (
        <Marker
          key={v.vehicle_id}
          coordinate={{ latitude: v.lat, longitude: v.lon }}
          anchor={{ x: 0.5, y: 0.5 }}
          flat
          rotation={v.bearing ?? 0}
          title={`${route.short_name} · vehicle ${v.vehicle_id}`}
          description={v.near_stop ? `Near ${v.near_stop.name}` : 'Between stops'}>
          <View style={[styles.vehicle, { backgroundColor: color }]}>
            <Text style={styles.arrow}>▲</Text>
          </View>
        </Marker>
      ))}
    </MapView>
  );
}

const styles = StyleSheet.create({
  loading: { flex: 1 },
  stop: {
    width: 14,
    height: 14,
    borderRadius: 7,
    backgroundColor: '#fff',
    borderWidth: 3,
    borderColor: '#111',
  },
  vehicle: {
    width: 24,
    height: 24,
    borderRadius: 12,
    borderWidth: 2,
    borderColor: '#fff',
    alignItems: 'center',
    justifyContent: 'center',
  },
  arrow: { color: '#fff', fontSize: 10, lineHeight: 12 },
});
