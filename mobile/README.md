# WaitWise app

React Native app (Expo, Expo Router) for iOS and Android. It reads everything
from the WaitWise API (`src/api/` in the repo root).

## Run it

```bash
cd mobile
npm install
npx expo start
```

Scan the QR code with the Expo Go app (iOS: Camera app). Press `w` to open it
in a browser instead.

The API address defaults to the project server. To use a local API:

```bash
EXPO_PUBLIC_API_URL=http://<your-computer-ip>:8000 npx expo start
```

## Screens

| Tab | Route | What it shows |
|---|---|---|
| Favourites | `/` | Saved routes (stop + route + direction) with the next arrivals, refreshed every 20 s |
| Nearby | `/nearby` | Stations and stops within 500 m of you (Union Station if location is off) |
| (both) | `/place/[id]` | Every route and direction at a station or stop; ☆ saves a favourite |
| (both) | `/route/[id]` | Map of one route direction with live buses and streetcars, and the next arrivals at your stop; tap any route row to open it |

Favourites are stored on the phone.

The map uses `react-native-maps` (Apple Maps on iOS, Google Maps on Android).
It has no web version, so on the web the screen shows the server dashboard's
map instead (`/#stop=…&route=…&dir=…&embed=1`). The TTC does not publish
subway train positions, so subway routes show the line only.

## Layout

```
src/
├── app/                  # routes only
│   ├── _layout.tsx       # providers and the two tabs
│   └── (favourites,nearby)/
│       ├── _layout.tsx   # one stack per tab
│       ├── index.tsx     # Favourites
│       ├── nearby.tsx    # Nearby
│       ├── place/[id].tsx
│       └── route/[id].tsx
├── screens/              # screen bodies
├── components/           # route chip, arrival times, cards, …
├── hooks/                # favourites, arrivals, route map, location, theme
├── lib/                  # API client and formatting
└── constants/theme.ts
```

## Checks

```bash
npm run typecheck
npm run lint
```
