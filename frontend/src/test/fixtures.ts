import type { Checkpoint, Plan, Route } from '../api'

export function checkpoint(changes: Partial<Checkpoint> = {}): Checkpoint {
  return {
    mile: 0,
    lat: 40,
    lon: -100,
    eta: '2027-01-02T08:00-06:00',
    wind_mph: 10,
    gust_mph: 15,
    rain_in_hr: 0,
    snow_in_hr: 0,
    level: 'LOW',
    reasons: [],
    ...changes,
  }
}

export function route(changes: Partial<Route> = {}): Route {
  return {
    rank: 1,
    distance_miles: 100,
    duration_s: 7200,
    arrival: '2027-01-02T10:00-06:00',
    is_open: true,
    max_level: 'LOW',
    average_risk: 0,
    miles_by_level: { LOW: 100, MODERATE: 0, HIGH: 0, SEVERE: 0, NO_TRAVEL: 0 },
    line: [
      [-100, 40],
      [-98, 40],
    ],
    checkpoints: [checkpoint(), checkpoint({ mile: 100, lon: -98, eta: '2027-01-02T10:00-06:00' })],
    ...changes,
  }
}

export function miles(changes: Partial<Route['miles_by_level']>): Route['miles_by_level'] {
  return { LOW: 0, MODERATE: 0, HIGH: 0, SEVERE: 0, NO_TRAVEL: 0, ...changes }
}

export const plan: Plan = {
  routing: 'TomTom (truck profile)',
  timezone: 'America/Chicago',
  weather_grid_miles: 3,
  recommendation: 'It has no Severe miles.',
  better_departure: null,
  routes: [
    route(),
    route({
      rank: 2,
      duration_s: 6000,
      max_level: 'SEVERE',
      miles_by_level: miles({ LOW: 60, SEVERE: 40 }),
    }),
  ],
  heatmap: {
    step_deg: 0.2,
    hours: Array.from({ length: 49 }, (_, h) => 1798898400 + h * 3600),
    points: [{ lat: 40, lon: -100, severity: Array.from({ length: 49 }, (_, h) => h / 12) }],
  },
}
