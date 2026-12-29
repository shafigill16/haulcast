import type { Level } from './api'

/** Worst last, the same order as the server. */
export const LEVELS: Level[] = ['LOW', 'MODERATE', 'HIGH', 'SEVERE', 'NO_TRAVEL']

export const RISK: Record<Level, { label: string; color: string; onColor: string }> = {
  LOW: { label: 'Low', color: '#5f9e82', onColor: '#10231b' },
  MODERATE: { label: 'Moderate', color: '#f2b705', onColor: '#2b2100' },
  HIGH: { label: 'High', color: '#e2711d', onColor: '#241002' },
  SEVERE: { label: 'Severe', color: '#b3202c', onColor: '#ffffff' },
  NO_TRAVEL: { label: 'No Travel', color: '#43124f', onColor: '#ffffff' },
}
