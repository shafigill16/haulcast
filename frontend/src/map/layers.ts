/** What the map draws, from bottom to top: heatmap, routes, selected route, checkpoints. */
import type { FeatureCollection } from 'geojson'
import type { ExpressionSpecification, Map as MapLibre } from 'maplibre-gl'
import { LEVELS, RISK } from '../risk'

const EMPTY: FeatureCollection = { type: 'FeatureCollection', features: [] }

// Roads and towns are clear at this zoom, and the forecast has no finer detail to show.
export const MAX_ZOOM = 11

const levelColor = [
  'match',
  ['get', 'level'],
  ...LEVELS.flatMap((level) => [level, RISK[level].color]),
  RISK.LOW.color,
] as unknown as ExpressionSpecification

/**
 * Pixels per grid step, doubling with every zoom. The kernel and `heatmap-intensity` are matched to
 * this spacing at 40 degrees north, so the density on the map equals the risk itself and the colors
 * mean the levels. Mercator spreads the points further apart to the north, so the radius follows.
 */
export function heatRadius(step: number, latitude: number): ExpressionSpecification {
  const cos = (degrees: number) => Math.cos((degrees * Math.PI) / 180)
  const spread = Math.sqrt(cos(40) / cos(latitude))
  const pixels = (zoom: number) => ((step * 512) / 360) * 2 ** zoom * 2.4 * spread
  return ['interpolate', ['exponential', 2], ['zoom'], 0, pixels(0), MAX_ZOOM, pixels(MAX_ZOOM)]
}

export function addLayers(map: MapLibre) {
  for (const id of ['heat', 'routes', 'selected', 'checkpoints'])
    map.addSource(id, { type: 'geojson', data: EMPTY })
  const labels = map.getStyle().layers.find((layer) => layer.type === 'symbol')?.id
  map.addLayer(
    {
      id: 'heat',
      type: 'heatmap',
      source: 'heat',
      paint: {
        'heatmap-weight': ['coalesce', ['feature-state', 'risk'], 0],
        'heatmap-intensity': 0.82,
        'heatmap-opacity': 0.75,
        'heatmap-color': [
          'interpolate',
          ['linear'],
          ['heatmap-density'],
          0,
          'rgba(95,158,130,0)',
          0.06,
          'rgba(95,158,130,0.35)',
          0.22,
          RISK.LOW.color,
          0.3,
          RISK.MODERATE.color,
          0.45,
          RISK.MODERATE.color,
          0.55,
          RISK.HIGH.color,
          0.7,
          RISK.HIGH.color,
          0.8,
          RISK.SEVERE.color,
          0.93,
          RISK.SEVERE.color,
          1,
          RISK.NO_TRAVEL.color,
        ],
      },
    },
    labels,
  )
  // The selected route is drawn again on top, because routes share roads.
  const styles = [
    { source: 'routes', color: '#7d919d', width: 3, edge: 6 },
    { source: 'selected', color: '#1f4e8c', width: 5, edge: 9 },
  ]
  const layout = { 'line-join': 'round', 'line-cap': 'round' } as const
  for (const { source, color, width, edge } of styles) {
    map.addLayer({
      id: `${source}-edge`,
      type: 'line',
      source,
      layout,
      paint: { 'line-color': '#fff', 'line-width': edge },
    })
    map.addLayer({
      id: `${source}-line`,
      type: 'line',
      source,
      layout,
      paint: { 'line-color': color, 'line-width': width },
    })
  }
  // A wide invisible line makes a route easy to click or tap.
  map.addLayer({
    id: 'route-hit',
    type: 'line',
    source: 'routes',
    layout,
    paint: { 'line-opacity': 0, 'line-width': 22 },
  })
  // Every route shows its checkpoints; the selected route's are larger and on top.
  const selected = ['get', 'selected'] as ExpressionSpecification
  map.addLayer({
    id: 'checkpoints',
    type: 'circle',
    source: 'checkpoints',
    layout: { 'circle-sort-key': ['case', selected, 1, 0] },
    paint: {
      'circle-color': levelColor,
      'circle-radius': [
        'interpolate',
        ['linear'],
        ['zoom'],
        3,
        ['case', selected, 3, 1.5],
        6,
        ['case', selected, 6, 3.5],
        9,
        ['case', selected, 8, 5],
      ],
      'circle-stroke-color': '#fff',
      'circle-stroke-width': ['case', selected, 1.5, 1],
    },
  })
  // Arrival times. MapLibre leaves out the ones that would overlap, and adds them on zooming in.
  map.addLayer({
    id: 'arrival-times',
    type: 'symbol',
    source: 'checkpoints',
    filter: selected,
    layout: {
      'text-field': ['get', 'time'],
      'text-font': ['Noto Sans Regular'],
      'text-size': 12,
      'text-anchor': 'left',
      'text-offset': [0.9, 0],
      'text-padding': 8,
    },
    paint: { 'text-color': '#14232c', 'text-halo-color': '#fff', 'text-halo-width': 1.5 },
  })
}
