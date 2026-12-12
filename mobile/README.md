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

Favourites are stored on the phone.

## Layout

```
src/
├── app/                  # routes only
│   ├── _layout.tsx       # providers and the two tabs
│   └── (favourites,nearby)/
│       ├── _layout.tsx   # one stack per tab
│       ├── index.tsx     # Favourites
│       ├── nearby.tsx    # Nearby
│       └── place/[id].tsx
├── screens/              # screen bodies
├── components/           # route chip, arrival times, cards, …
├── hooks/                # favourites, arrivals, location, theme
├── lib/                  # API client and formatting
└── constants/theme.ts
```

## Checks

```bash
npm run typecheck
npm run lint
```
