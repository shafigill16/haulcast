import type { Place, TripRequest } from './api'
import { nextHour } from './trip'

/** Every trip has its own address, so it can be shared or reopened. */
export function linkFor(trip: Omit<TripRequest, 'departure'> & { departure?: string }): string {
  const query = new URLSearchParams({
    from: placeText(trip.origin),
    to: placeText(trip.destination),
    ...(trip.departure && { leave: trip.departure }),
    load: String(trip.load_lb),
    every: String(trip.interval_miles),
  })
  return `/?${query}`
}

/**
 * The trip in an address, or null if there is none or it is broken. A departure that has passed
 * becomes the next hour at the origin, so an old link still opens a useful trip.
 */
export function tripFrom(search: string, now = new Date()): TripRequest | null {
  const query = new URLSearchParams(search)
  const origin = readPlace(query.get('from'))
  const destination = readPlace(query.get('to'))
  const load = Number(query.get('load') || NaN)
  const every = [10, 25, 50].find((miles) => String(miles) === query.get('every'))
  if (!origin || !destination || !every) return null
  if (!Number.isInteger(load) || load < 0 || load > 100_000) return null

  const soonest = nextHour(origin.timezone, now)
  const leave = query.get('leave') ?? ''
  const usable = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(leave) && leave > soonest
  return {
    origin,
    destination,
    departure: usable ? leave : soonest,
    load_lb: load,
    interval_miles: every as TripRequest['interval_miles'],
  }
}

function placeText({ name, lat, lon, timezone }: Place): string {
  return [name, lat, lon, timezone].join('|')
}

function readPlace(text: string | null): Place | null {
  const [name, lat, lon, timezone, ...rest] = (text ?? '').split('|')
  const place = { name, lat: Number(lat || NaN), lon: Number(lon || NaN), timezone }
  const valid = name && rest.length === 0 && Math.abs(place.lat) <= 90 && Math.abs(place.lon) <= 180
  return valid && isTimeZone(timezone) ? place : null
}

function isTimeZone(name: string | undefined): boolean {
  if (!name) return false
  try {
    new Intl.DateTimeFormat('en-US', { timeZone: name })
    return true
  } catch {
    return false
  }
}
