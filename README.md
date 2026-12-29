# Haulcast

Haulcast helps a truck driver choose the safest route. It finds three routes, checks the weather each
one will meet at the time the truck gets there, and recommends one.

You enter an origin, a destination, a departure time and the load weight. You get:

- three routes with distance, driving time, arrival and miles at each risk level
- a checkpoint every 10, 25 or 50 miles with its arrival time, wind, rain, snow and risk
- a recommendation with the reason in one sentence
- a map with a weather heatmap along the corridor and a 0 to 48 hour forecast slider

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

Tests never call an outside service.

## How it decides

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
stands for the road halfway to its neighbours, so the miles always add up to the route.

Where the rules leave room, these are the choices made:

- A value on a shared edge takes the higher level. Rain of 0.25 in/hr is High.
- A route with any No Travel miles ranks below every route without. If all three have them, the app says
  not to depart.
- Miles are compared to the whole mile and average risk to a tenth of a level. Finer differences are
  forecast noise, and chasing them could add hours of driving for nothing.
- Wind means the sustained speed. Gusts are shown on the map but do not change the risk.
- Departure is local time at the origin, and each arrival is local time at its checkpoint. Clock changes on
  the way are taken into account.

## How it works

```
React + MapLibre  ->  Django REST API  ->  TomTom       three truck routes
                                       ->  Open-Meteo   hourly forecast, place search
```

- `backend/trips/domain` holds the rules as plain Python with no Django and no network.
- `backend/trips/providers` holds one small client per outside service.
- `backend/trips/services.py` puts a trip together. Nothing is stored, so there is no database.

**Always three routes.** TomTom may return fewer alternatives than asked. The gap is filled with routes
through a point to the side of the fastest one. Detours that run up a dead end and back are cut out, and
anything over 1.6 times the fastest time is dropped. If fewer than three real routes remain, fewer are shown.

**Weather on arrival.** The routing service gives time along the route, so each checkpoint has its own
arrival time. Wind is interpolated between hours. Rain and snow use the hour the truck is in.

**A smooth slider.** All 48 hours arrive with the plan. Moving the slider changes MapLibre feature state,
which rebuilds no map tiles and calls no API. The heatmap is spaced so its colours match the risk levels,
and it is never calmer than a checkpoint it covers.

## Limits

- Open-Meteo's free plan counts every place as a call: 600 a minute and 10,000 a day. A trip uses at most
  420, and forecasts are cached for an hour. On very long trips nearby checkpoints share a forecast, and the
  page shows how far apart the forecasts are.
- Arrival times are driving time only, without fuel stops or required rest breaks.
- The truck is assumed to weigh 35,000 lb empty and to drive at most 65 mph.
- Departures can be up to 10 days ahead.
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
