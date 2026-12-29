import { describe, expect, it } from 'vitest'
import { firstMessage } from './api'
import { checkpoint, miles, route } from './test/fixtures'
import {
  duration,
  localTime,
  nextHour,
  positionAt,
  severityAt,
  shortTime,
  strip,
  timeIn,
  whyRecommended,
} from './trip'

describe('localTime', () => {
  it('shows the time at the place, not in the browser', () => {
    expect(localTime('2027-01-02T08:05-06:00')).toBe('Sat, Jan 2, 8:05 AM')
  })
})

describe('shortTime', () => {
  it('keeps the weekday', () => expect(shortTime('2027-01-02T08:05-06:00')).toBe('Sat 8:05 AM'))
})

describe('duration', () => {
  it.each([
    [59 * 60, '59 min'],
    [3600, '1 h 0 min'],
    [3600 * 17 + 60 * 59.7, '18 h 0 min'],
  ])('%d seconds', (seconds, text) => expect(duration(seconds)).toBe(text))
})

describe('severityAt', () => {
  it('blends between two hours', () => expect(severityAt([0, 2, 4], 0.5)).toBe(1))
  it('stays on the last hour', () => expect(severityAt([0, 2, 4], 9)).toBe(4))
})

describe('positionAt', () => {
  const trip = route()
  const start = Date.parse('2027-01-02T14:00Z') / 1000
  it('moves the truck between checkpoints', () =>
    expect(positionAt(trip, start + 3600)).toEqual([-99, 40]))
  it('waits at the start and at the end', () => {
    expect(positionAt(trip, start - 1)).toEqual([-100, 40])
    expect(positionAt(trip, start + 99999)).toEqual([-98, 40])
  })
})

describe('strip', () => {
  it('gives each checkpoint the road halfway to its neighbours', () => {
    const points = [
      checkpoint({ mile: 0 }),
      checkpoint({ mile: 50, level: 'SEVERE' }),
      checkpoint({ mile: 100 }),
    ]
    expect(strip(points).map((s) => [s.from, s.to])).toEqual([
      [0, 25],
      [25, 75],
      [75, 100],
    ])
  })
})

describe('whyRecommended', () => {
  it('names the first rule that separates the best two routes', () => {
    const best = route({ duration_s: 9000 })
    const other = route({ rank: 2, miles_by_level: miles({ LOW: 60, SEVERE: 40 }) })
    expect(whyRecommended([best, other])).toBe(
      'No Severe miles, against 40 on the next best route. It takes 30 min longer than the fastest.',
    )
  })
  it('falls through to travel time', () => {
    expect(whyRecommended([route(), route({ rank: 2, duration_s: 9000 })])).toBe(
      'Weather risk is equal on the best two routes, and this one is 30 min faster.',
    )
  })
  it('says when the runner-up is closed', () => {
    const closed = route({ rank: 2, is_open: false, miles_by_level: miles({ NO_TRAVEL: 12 }) })
    expect(whyRecommended([route(), closed])).toBe(
      'The next best route has 12 No Travel miles, so it is ruled out.',
    )
  })
  it('never recommends leaving when every route is closed', () => {
    const closed = route({ is_open: false, miles_by_level: miles({ NO_TRAVEL: 12 }) })
    expect(whyRecommended([closed])).toBe(
      'Do not depart at this time. Even the best route has 12 No Travel miles. Try another departure time.',
    )
  })
  it('handles a single route', () =>
    expect(whyRecommended([route()])).toBe('This is the only route found.'))
})

describe('firstMessage', () => {
  it('finds a nested field error', () =>
    expect(firstMessage({ origin: { lat: ['Too far north.'] } })).toBe('Too far north.'))
  it('gives nothing for an empty body', () => expect(firstMessage(null)).toBeNull())
})

describe('timeIn', () => {
  it('follows the clock change on the way', () => {
    const departure = Date.parse('2027-03-13T20:00-06:00') / 1000
    expect(timeIn('America/Chicago', departure + 10 * 3600)).toBe('Sun, Mar 14, 7:00 AM')
  })
})

describe('nextHour', () => {
  it('uses the clock at the origin, whatever the browser says', () => {
    const now = new Date('2026-12-30T02:10:00Z')
    expect(nextHour('America/New_York', now)).toBe('2026-12-29T22:00')
    expect(nextHour('America/Los_Angeles', now)).toBe('2026-12-29T19:00')
  })
  it('crosses midnight', () =>
    expect(nextHour('UTC', new Date('2026-12-31T23:30:00Z'))).toBe('2027-01-01T00:00'))
})

describe('positionAt on a bend', () => {
  it('keeps the truck on the road between checkpoints', () => {
    const bend = route({
      line: [
        [-100, 40],
        [-100, 41],
        [-98, 41],
      ],
    })
    const [lon, lat] = positionAt(bend, Date.parse('2027-01-02T14:10Z') / 1000)
    expect(lon).toBeCloseTo(-100)
    expect(lat).toBeGreaterThan(40)
    expect(lat).toBeLessThan(41)
  })
})
