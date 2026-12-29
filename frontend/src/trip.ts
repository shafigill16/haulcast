import type { Checkpoint, Level, Route } from './api'

const clock = new Intl.DateTimeFormat('en-US', {
  weekday: 'short',
  month: 'short',
  day: 'numeric',
  hour: 'numeric',
  minute: '2-digit',
  timeZone: 'UTC',
})

/** The wall clock at the place. The offset is dropped so the browser's own zone never shifts it. */
export function localTime(iso: string): string {
  return clock.format(new Date(`${iso.slice(0, 16)}Z`)).replaceAll('\u202f', ' ')
}

/** Weekday and time only, for tables. */
export function shortTime(iso: string): string {
  return localTime(iso).replace(/, \w+ \d+,/, '')
}

export function duration(seconds: number): string {
  const minutes = Math.round(seconds / 60)
  return minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`
}

export function severityAt(severity: number[], hour: number): number {
  const before = Math.min(Math.floor(hour), severity.length - 1)
  const after = Math.min(before + 1, severity.length - 1)
  return severity[before] + (severity[after] - severity[before]) * (hour - before)
}

/** Where the truck is on this route at a moment (unix seconds), as [lon, lat]. */
export function positionAt(route: Route, when: number): [number, number] {
  const points = route.checkpoints
  const next = points.findIndex((point) => Date.parse(point.eta) / 1000 >= when)
  if (next === 0) return [points[0].lon, points[0].lat]
  const b = points.at(next)!
  if (next === -1) return [b.lon, b.lat]
  const a = points[next - 1]
  const from = Date.parse(a.eta) / 1000
  const span = Date.parse(b.eta) / 1000 - from
  const share = span ? (when - from) / span : 1
  return [a.lon + (b.lon - a.lon) * share, a.lat + (b.lat - a.lat) * share]
}

export interface Stretch {
  from: number
  to: number
  checkpoint: Checkpoint
}

/** The road each checkpoint stands for: halfway to its neighbours, as in the server's totals. */
export function strip(checkpoints: Checkpoint[]): Stretch[] {
  return checkpoints.map((checkpoint, i) => ({
    checkpoint,
    from: i === 0 ? checkpoint.mile : (checkpoints[i - 1].mile + checkpoint.mile) / 2,
    to:
      i === checkpoints.length - 1
        ? checkpoint.mile
        : (checkpoint.mile + checkpoints[i + 1].mile) / 2,
  }))
}

/** One plain sentence on why the first route won, following the ranking rules in order. */
export function whyRecommended(routes: Route[]): string {
  const [best, next] = routes
  const miles = (route: Route, level: Level) => Math.round(route.miles_by_level[level])
  const closedMiles = (route: Route) => Math.max(1, miles(route, 'NO_TRAVEL'))
  if (!best.is_open) {
    return `Do not depart at this time. Even the best route has ${closedMiles(best)} No Travel miles. Try another departure time.`
  }
  if (!next) return 'This is the only route found.'
  if (!next.is_open) {
    return `The next best route has ${closedMiles(next)} No Travel miles, so it is ruled out.`
  }

  const extra = best.duration_s - Math.min(...routes.map((route) => route.duration_s))
  const cost =
    extra >= 60
      ? ` It takes ${duration(extra)} longer than the fastest.`
      : ' It is also the fastest.'
  for (const [level, name] of [
    ['SEVERE', 'Severe'],
    ['HIGH', 'High'],
  ] as const) {
    const [mine, theirs] = [miles(best, level), miles(next, level)]
    if (mine !== theirs) {
      return `${mine || 'No'} ${name} miles, against ${theirs} on the next best route.${cost}`
    }
  }
  if (best.average_risk !== next.average_risk) {
    return `Lowest average risk: ${best.average_risk.toFixed(1)}, against ${next.average_risk.toFixed(1)} on the next best route.${cost}`
  }
  return `Weather risk is equal on the best two routes, and this one is ${duration(next.duration_s - best.duration_s)} faster.`
}
