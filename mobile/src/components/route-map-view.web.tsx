import type { Favourite } from '@/hooks/use-favourites';
import { dashboardUrl } from '@/lib/api';

type Props = { route: Favourite };

// react-native-maps has no web version; on the web, show the dashboard's
// map with the same route selected
export function RouteMapView({ route }: Props) {
  return (
    <iframe
      title="Route map"
      src={dashboardUrl(route.stop_id, route.route_id, route.direction_id)}
      style={{ border: 0, width: '100%', height: '100%' }}
    />
  );
}
