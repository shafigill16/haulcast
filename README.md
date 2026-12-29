<p align="center"><img src="frontend/public/favicon.svg" width="72" alt="Haulcast"></p>

# Haulcast

[![Checks](https://github.com/shafigill16/haulcast/actions/workflows/checks.yml/badge.svg)](https://github.com/shafigill16/haulcast/actions/workflows/checks.yml)

Haulcast helps a truck driver choose the safest route. It finds three routes, checks the weather each one
will meet at the time the truck gets there, and recommends one.

**Live: [haulcast.shafigill.com](https://haulcast.shafigill.com)**, or [open an example trip](https://haulcast.shafigill.com/?from=Sacramento%2C+California%2C+US%7C38.58157%7C-121.4944%7CAmerica%2FLos_Angeles&to=Salt+Lake+City%2C+Utah%2C+US%7C40.76078%7C-111.89105%7CAmerica%2FDenver&load=35000&every=25)

<p align="center">
  <img src="docs/screenshot.png" alt="Three truck routes from Sacramento to Salt Lake City on a map with a weather heatmap. The recommended route goes south around a mountain snowstorm; the two shorter routes are marked Severe and No Travel." width="100%">
</p>

You enter an origin, a destination, a departure time and the load weight. You get:

- three routes with distance, driving time, arrival and miles at each risk level
- a checkpoint every 10, 25 or 50 miles with its arrival time, wind, rain, snow and risk
- a recommendation, with the reason in plain words
- a better time to leave, when waiting up to 24 hours is safer or gets the truck there sooner
- a map with every route, its checkpoints and arrival times, and a weather heatmap along the corridor with a
  0 to 48 hour forecast slider
- a link to the trip, to share or reopen

## Run it

You need Python 3.13 with [uv](https://docs.astral.sh/uv/), and Node 22 or later.

```sh
# Terminal 1: the API on http://127.0.0.1:8000
cd backend
cp .env.example .env      # add a TomTom key here for truck routing
uv run --env-file .env manage.py runserver

# Terminal 2: the app on http://localhost:5173
cd frontend
npm install
npm run dev
```

A free key comes from [TomTom](https://my.tomtom.com) (Keys, then API & SDK Keys). Without one the app
still works, but routes come from OSRM's public server, which plans for cars. The page says which is used.

```sh
cd backend && uv run pytest && uv run ruff check
cd frontend && npm test && npm run lint && npm run build
```

Tests never call an outside service. GitHub runs all of this on every push.

## How it decides

<p align="center">
  <img src="docs/decision.svg" alt="Five steps. One: three different routes for this truck. Two: a checkpoint every 10, 25 or 50 miles with its arrival time. Three: the weather at that place in that hour. Four: the worst of wind, rain and snow, raised by a heavy load. Five: rank by No Travel miles, Severe miles, High miles, average risk, then time." width="100%">
</p>

**Risk at a checkpoint** is the worst of wind, rain and snow
([`risk.py`](backend/trips/domain/risk.py)):

| | Low | Moderate | High | Severe | No Travel |
| --- | --- | --- | --- | --- | --- |
| Wind, mph | under 25 | 25 to 34 | 35 to 44 | 45 to 54 | 55 and over |
| Rain, in/hr | under 0.10 | 0.10 to 0.25 | 0.25 to 0.50 | 0.50 to 1.00 | over 1.00 |
| Snow, in/hr | under 0.5 | 0.5 to 1.0 | 1.0 to 2.0 | 2.0 to 3.0 | over 3.0 |

The load can raise it: wind of 35 to 44 mph is Severe over 40,000 lb, and 45 to 54 mph is No Travel
over 30,000 lb.

**The recommended route** ([`recommend.py`](backend/trips/domain/recommend.py)) has the fewest Severe
miles, then the fewest High miles, then the lowest average risk, then the shortest time. A checkpoint
stands for the road halfway to its neighbors, so the miles always add up to the route.

Where the rules leave room, these are the choices made:

- A value on a shared edge takes the higher level. Rain of 0.25 in/hr is High.
- A route with any No Travel miles ranks below every route without. If all three have them, the app says
  not to depart.
- Miles are compared to the whole mile, and average risk within a quarter of a level counts as equal. Finer
  differences are forecast noise, and chasing them could add hours of driving for nothing.
- Wind means the sustained speed. Gusts are shown on the map but do not change the risk.
- Departure is local time at the origin, and each arrival is local time at its checkpoint. Clock changes on
  the way are taken into account.

## How it works

<p align="center">
  <img src="docs/architecture.svg" alt="The browser runs a React app with a MapLibre map and sends the trip to a Django API. The planner uses provider clients to ask TomTom for truck routes and Open-Meteo for hourly weather, then applies the risk and ranking rules. Map tiles come from OpenFreeMap. Nothing is stored." width="100%">
</p>

| Where | What |
| --- | --- |
| [`backend/trips/domain`](backend/trips/domain) | The rules, as plain Python with no Django and no network: risk, ranking, best departure, checkpoints, forecast lookup, heatmap grid |
| [`backend/trips/providers`](backend/trips/providers) | One small client per outside service |
| [`backend/trips/alternatives.py`](backend/trips/alternatives.py) | The search for three different routes |
| [`backend/trips/services.py`](backend/trips/services.py) | Puts one trip together |
| [`frontend/src`](frontend/src) | The page: form, route cards and forecast slider |
| [`frontend/src/map`](frontend/src/map) | What the map draws |

**Always three routes.** TomTom may return fewer alternatives than asked. The gap is filled with routes
through a point to the side of the best one. Detours that run up a dead end and back are cut out, and
anything over 1.6 times its driving time is dropped. If fewer than three real routes remain, fewer are shown.

**Weather on arrival.** The routing service gives time along the route, so each checkpoint has its own
arrival time. Wind is interpolated between hours. Rain and snow use the hour the truck is in.

**The best time to leave.** The same routes are scored again for each of the next 24 hours. The app suggests the
hour with the fewest Severe miles, then High miles, then the earliest arrival, and only if that is safer or
arrives at least 30 minutes sooner ([`departure.py`](backend/trips/domain/departure.py)). It costs no extra
weather calls. Driving times are kept from the first search, and planning the suggested hour checks them again.

**A smooth slider.** All 48 hours arrive with the plan. Moving the slider changes MapLibre feature state,
which rebuilds no map tiles and calls no API. The heatmap is spaced so its colors match the risk levels,
and it is never calmer than a checkpoint it covers.

## API

| Request | Answer |
| --- | --- |
| `GET /api/places/?q=denver` | Up to 8 places in the US, Canada and Mexico, each with its time zone |
| `POST /api/trips/plan/` | The routes, best first, the reason for the recommendation, a better departure if there is one, and the heatmap |

```json
{
  "origin": { "name": "Sacramento", "lat": 38.58, "lon": -121.49, "timezone": "America/Los_Angeles" },
  "destination": { "name": "Salt Lake City", "lat": 40.76, "lon": -111.89, "timezone": "America/Denver" },
  "departure": "2026-12-30T11:00",
  "load_lb": 35000,
  "interval_miles": 10
}
```

[`frontend/src/api.ts`](frontend/src/api.ts) describes every field of the answer. Errors carry a sentence the
page can show: 400 for bad input, 422 when there is no road or no forecast, 429 for too many requests, and 502
when an outside service fails.

## Limits

- Open-Meteo's free plan counts every place as a call: 600 a minute and 10,000 a day. A trip uses at most
  420, and forecasts are cached for an hour. On very long trips nearby checkpoints share a forecast, and the
  page shows how far apart the forecasts are.
- Arrival times are driving time only, without fuel stops or required rest breaks.
- The truck is assumed to weigh 35,000 lb empty and to drive at most 65 mph.
- Departures can be up to 10 days ahead. A shared link whose departure has passed opens with the next hour.
- A cross-country trip takes about 20 seconds, mostly TomTom's route search.

## Deploy

One container serves the API and the built frontend. It runs beside an existing Caddy, on the same Docker
network, and opens no port of its own.

```sh
docker build -t haulcast .
cd deploy
# .env holds TOMTOM_API_KEY, SITE_HOST (the public name) and PROXY_NETWORK (Caddy's network)
docker compose up -d
```

Then add [`deploy/Caddyfile`](deploy/Caddyfile) to Caddy's own file and reload it.

## Credits

Routes by [TomTom](https://www.tomtom.com) or [OSRM](https://project-osrm.org). Weather and place search by
[Open-Meteo](https://open-meteo.com) (CC BY 4.0). Map by [OpenFreeMap](https://openfreemap.org),
© [OpenMapTiles](https://openmaptiles.org), data from [OpenStreetMap](https://www.openstreetmap.org/copyright).
