import { describe, expect, it } from 'vitest'
import type { TripRequest } from './api'
import { linkFor, tripFrom } from './link'

const trip: TripRequest = {
  origin: {
    name: 'Sacramento, California, US',
    lat: 38.58,
    lon: -121.49,
    timezone: 'America/Los_Angeles',
  },
  destination: {
    name: 'León, Guanajuato, MX',
    lat: 21.12,
    lon: -101.68,
    timezone: 'America/Mexico_City',
  },
  departure: '2026-12-30T11:00',
  load_lb: 35000,
  interval_miles: 10,
}
const before = new Date('2026-12-30T12:00:00Z')
const after = new Date('2026-12-30T21:00:00Z')

function read(link: string, now = before) {
  return tripFrom(new URL(link, 'https://example.test').search, now)
}

describe('share link', () => {
  it('opens the same trip', () => expect(read(linkFor(trip))).toEqual(trip))

  it('moves a departure that has passed to the next hour at the origin', () =>
    expect(read(linkFor(trip), after)?.departure).toBe('2026-12-30T14:00'))

  it('leaves out the departure for a link that never gets old', () => {
    const { departure: _, ...timeless } = trip
    expect(read(linkFor(timeless), after)?.departure).toBe('2026-12-30T14:00')
  })

  it.each([
    '',
    '?from=Denver',
    '?from=A|91|0|UTC&to=B|1|1|UTC&load=1&every=10',
    '?from=A|x|0|UTC&to=B|1|1|UTC&load=1&every=10',
    '?from=A|1|0|Mars/Base&to=B|1|1|UTC&load=1&every=10',
    '?from=A|1|0|UTC&to=B|1|1|UTC&load=-5&every=10',
    '?from=A|1|0|UTC&to=B|1|1|UTC&load=1&every=7',
  ])('ignores a broken link: %s', (search) => expect(tripFrom(search, before)).toBeNull())
})
