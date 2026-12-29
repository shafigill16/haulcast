import {
  LngLatBounds,
  Map as MapLibre,
  Marker,
  NavigationControl,
  Popup,
  setWorkerUrl,
  type ExpressionSpecification,
  type GeoJSONSource,
} from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import type { Feature, FeatureCollection } from 'geojson'
import { useEffect, useRef, useState } from 'react'
import type { Checkpoint, Plan } from './api'
import { LEVELS, RISK } from './risk'
import { localTime, positionAt, severityAt } from './trip'

setWorkerUrl(workerUrl)

const STYLE = 'https://tiles.openfreemap.org/styles/positron'
const EMPTY: FeatureCollection = { type: 'FeatureCollection', features: [] }

// Roads and towns are clear at this zoom, and the forecast has no finer detail to show.
const MAX_ZOOM = 11

const levelColor = [
  'match',
  ['get', 'level'],
  ...LEVELS.flatMap((level) => [level, RISK[level].color]),
  RISK.LOW.color,
] as unknown as ExpressionSpecification

interface Props {
  plan: Plan | null
  selected: number
  hour: number
  hovered: Checkpoint | null
  onSelect: (index: number) => void
}

export default function MapView({ plan, selected, hour, hovered, onSelect }: Props) {
  const container = useRef<HTMLDivElement>(null)
  const [map, setMap] = useState<MapLibre | null>(null)
  const popup = useRef(new Popup({ offset: 10 }))
  const latest = useRef({ onSelect, selected })
  useEffect(() => {
    latest.current = { onSelect, selected }
  })

  useEffect(() => {
    const created = new MapLibre({
      container: container.current!,
      style: STYLE,
      center: [-97, 39.5],
      zoom: 3.6,
      maxZoom: MAX_ZOOM,
      dragRotate: false,
      pitchWithRotate: false,
    })
    created.touchZoomRotate.disableRotation()
    created.addControl(new NavigationControl({ showCompass: false }), 'top-right')
    created.on('load', () => {
      addLayers(created)
      created.on('click', (event) => {
        const [checkpoint] = created.queryRenderedFeatures(event.point, { layers: ['checkpoints'] })
        if (checkpoint) return showPopup(created, popup.current, checkpoint)
        const hits = created
          .queryRenderedFeatures(event.point, { layers: ['route-hit'] })
          .map((feature) => feature.properties.index as number)
        // Routes share roads. A click on the selected one must not jump to another.
        const { selected, onSelect } = latest.current
        if (hits.length && !hits.includes(selected)) onSelect(Math.min(...hits))
      })
      for (const layer of ['route-hit', 'checkpoints']) {
        created.on('mouseenter', layer, () => (created.getCanvas().style.cursor = 'pointer'))
        created.on('mouseleave', layer, () => (created.getCanvas().style.cursor = ''))
      }
      setMap(created)
    })
    return () => {
      setMap(null)
      created.remove()
    }
  }, [])

  // A new plan: new lines and a new heatmap grid, then fit everything in view.
  useEffect(() => {
    if (!map || !plan) return
    source(map, 'routes').setData({
      type: 'FeatureCollection',
      features: plan.routes.map((route, index) => ({
        type: 'Feature',
        properties: { index },
        geometry: { type: 'LineString', coordinates: route.line },
      })),
    })
    source(map, 'heat').setData({
      type: 'FeatureCollection',
      features: plan.heatmap.points.map((point, id) => ({
        type: 'Feature',
        id,
        properties: {},
        geometry: { type: 'Point', coordinates: [point.lon, point.lat] },
      })),
    })
    const bounds = new LngLatBounds()
    plan.routes.forEach((route) => route.line.forEach((point) => bounds.extend(point)))
    map.setPaintProperty(
      'heat',
      'heatmap-radius',
      heatRadius(plan.heatmap.step_deg, bounds.getCenter().lat),
    )
    map.fitBounds(bounds, { padding: { top: 50, left: 50, right: 60, bottom: 170 }, duration: 900 })
  }, [map, plan])

  // Moving the slider only changes feature state, which the GPU reads directly: no tile is rebuilt.
  useEffect(() => {
    if (!map || !plan) return
    plan.heatmap.points.forEach((point, id) =>
      map.setFeatureState({ source: 'heat', id }, { risk: severityAt(point.severity, hour) / 4 }),
    )
  }, [map, plan, hour])

  useEffect(() => {
    if (!map || !plan) return
    const route = plan.routes[selected]
    popup.current.remove()
    source(map, 'selected').setData({
      type: 'Feature',
      properties: {},
      geometry: { type: 'LineString', coordinates: route.line },
    })
    source(map, 'checkpoints').setData({
      type: 'FeatureCollection',
      features: route.checkpoints.map((point) => ({
        type: 'Feature',
        properties: { level: point.level, checkpoint: JSON.stringify(point) },
        geometry: { type: 'Point', coordinates: [point.lon, point.lat] },
      })),
    })
  }, [map, plan, selected])

  useMarker(
    map,
    'truck',
    plan && positionAt(plan.routes[selected], plan.heatmap.hours[0] + hour * 3600),
  )
  useMarker(map, 'hover', hovered && [hovered.lon, hovered.lat])

  return (
    <div
      ref={container}
      style={{ position: 'absolute', inset: 0 }}
      aria-label="Map of the routes"
      role="region"
    />
  )
}

function useMarker(map: MapLibre | null, kind: 'truck' | 'hover', at: [number, number] | null) {
  const [lon, lat] = at ?? [null, null]
  const marker = useRef<Marker | null>(null)
  useEffect(() => {
    if (!map || lon === null || lat === null) {
      marker.current?.remove()
      marker.current = null
      return
    }
    if (!marker.current) {
      const element = document.createElement('div')
      element.style.cssText =
        kind === 'truck'
          ? 'width:22px;height:22px;border-radius:50%;background:#1f4e8c;border:4px solid #fff;box-shadow:0 0 0 2px #1f4e8c;pointer-events:none'
          : 'width:26px;height:26px;border-radius:50%;border:4px solid #14232c;pointer-events:none'
      if (kind === 'truck') element.title = 'Truck position'
      marker.current = new Marker({ element }).setLngLat([lon, lat]).addTo(map)
    }
    marker.current.setLngLat([lon, lat])
  }, [map, kind, lon, lat])
  useEffect(
    () => () => {
      marker.current?.remove()
      marker.current = null
    },
    [map],
  )
}

function source(map: MapLibre, id: string): GeoJSONSource {
  return map.getSource(id) as GeoJSONSource
}

/**
 * Pixels per grid step, doubling with every zoom. The kernel and `heatmap-intensity` are matched to
 * this spacing at 40 degrees north, so the density on the map equals the risk itself and the colours
 * mean the levels. Mercator spreads the points further apart to the north, so the radius follows.
 */
function heatRadius(step: number, latitude: number): ExpressionSpecification {
  const cos = (degrees: number) => Math.cos((degrees * Math.PI) / 180)
  const spread = Math.sqrt(cos(40) / cos(latitude))
  const pixels = (zoom: number) => ((step * 512) / 360) * 2 ** zoom * 2.4 * spread
  return ['interpolate', ['exponential', 2], ['zoom'], 0, pixels(0), MAX_ZOOM, pixels(MAX_ZOOM)]
}

function addLayers(map: MapLibre) {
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
  map.addLayer({
    id: 'checkpoints',
    type: 'circle',
    source: 'checkpoints',
    paint: {
      'circle-color': levelColor,
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 3, 3, 6, 6, 9, 8],
      'circle-stroke-color': '#fff',
      'circle-stroke-width': 1.5,
    },
  })
}

function showPopup(map: MapLibre, popup: Popup, feature: Feature) {
  const point: Checkpoint = JSON.parse(feature.properties!.checkpoint)
  const lines = [
    `Mile ${Math.round(point.mile)}: ${RISK[point.level].label} risk`,
    localTime(point.eta),
    `Wind ${Math.round(point.wind_mph)} mph${point.gust_mph === null ? '' : `, gusts ${Math.round(point.gust_mph)}`}`,
    `Rain ${point.rain_in_hr.toFixed(2)} in/hr`,
    `Snow ${point.snow_in_hr.toFixed(1)} in/hr`,
    ...(point.reasons.length ? [`Cause: ${point.reasons.join(', ')}`] : []),
  ]
  const body = document.createElement('div')
  body.style.cssText = 'font:500 14px/1.5 "Overpass Variable",sans-serif;color:#14232c'
  lines.forEach((text, i) => {
    const row = document.createElement('div')
    row.textContent = text
    if (i === 0) row.style.fontWeight = '750'
    body.append(row)
  })
  popup.setLngLat([point.lon, point.lat]).setDOMContent(body).addTo(map)
}
