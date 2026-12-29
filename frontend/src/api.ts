export type Level = 'LOW' | 'MODERATE' | 'HIGH' | 'SEVERE' | 'NO_TRAVEL'

export interface Place {
  name: string
  lat: number
  lon: number
  timezone: string
}

/** One stop for the weather, with the forecast for the hour the truck gets there. */
export interface Checkpoint {
  mile: number
  lat: number
  lon: number
  /** Local time at the checkpoint, with its offset. */
  eta: string
  wind_mph: number
  gust_mph: number | null
  rain_in_hr: number
  snow_in_hr: number
  level: Level
  reasons: string[]
}

export interface Route {
  rank: number
  distance_miles: number
  duration_s: number
  arrival: string
  is_open: boolean
  max_level: Level
  average_risk: number
  miles_by_level: Record<Level, number>
  /** [lon, lat] pairs. */
  line: [number, number][]
  checkpoints: Checkpoint[]
}

export interface Heatmap {
  /** Degrees between neighboring points. */
  step_deg: number
  /** Unix seconds, one per hour from departure. */
  hours: number[]
  /** Severity runs from 0 (calm) to 4 (No Travel), one value per hour. */
  points: { lat: number; lon: number; severity: number[] }[]
}

export interface Plan {
  routing: string
  /** The origin's time zone, in which departure and the forecast hours are read. */
  timezone: string
  /** How far apart the forecasts behind the checkpoints are. */
  weather_grid_miles: number
  /** Why the first route won, or that the driver should not depart. */
  recommendation: string
  /** A better hour in the next day. The departure is null when every hour has a closed road. */
  better_departure: { departure: string | null; text: string } | null
  /** Best first. */
  routes: Route[]
  heatmap: Heatmap
}

export interface TripRequest {
  origin: Place
  destination: Place
  departure: string
  load_lb: number
  interval_miles: 10 | 25 | 50
}

export async function searchPlaces(query: string, signal: AbortSignal): Promise<Place[]> {
  return read(await fetch(`/api/places/?q=${encodeURIComponent(query)}`, { signal }))
}

export async function planTrip(trip: TripRequest): Promise<Plan> {
  return read(
    await fetch('/api/trips/plan/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(trip),
    }),
  )
}

async function read<T>(response: Response): Promise<T> {
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) throw new Error(firstMessage(body) ?? 'The server did not answer. Try again.')
  return body as T
}

/** The first sentence in a Django REST Framework error, however deep it is nested. */
export function firstMessage(body: unknown): string | null {
  if (typeof body === 'string') return body
  if (body && typeof body === 'object') {
    for (const value of Object.values(body)) {
      const message = firstMessage(value)
      if (message) return message
    }
  }
  return null
}
