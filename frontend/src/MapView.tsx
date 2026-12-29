import {
  LngLatBounds,
  Map as MapLibre,
  NavigationControl,
  Popup,
  setWorkerUrl,
  type GeoJSONSource,
} from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { useEffect, useRef, useState } from 'react'
import type { Checkpoint, Plan } from './api'
import './map/map.css'
import { MAX_ZOOM, addLayers, heatRadius } from './map/layers'
import { showPopup, useMarker, useRouteLabels } from './map/markers'
import { positionAt, severityAt, shortTime } from './trip'

setWorkerUrl(workerUrl)

const STYLE = 'https://tiles.openfreemap.org/styles/positron'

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
    map.fitBounds(bounds, { padding: { top: 50, left: 50, right: 60, bottom: 215 }, duration: 900 })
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
      features: plan.routes.flatMap((route, index) =>
        route.checkpoints.map((point) => ({
          type: 'Feature' as const,
          properties: {
            route: route.rank,
            selected: index === selected,
            level: point.level,
            time: shortTime(point.eta),
            checkpoint: JSON.stringify(point),
          },
          geometry: { type: 'Point' as const, coordinates: [point.lon, point.lat] },
        })),
      ),
    })
  }, [map, plan, selected])

  useMarker(
    map,
    'truck',
    plan && positionAt(plan.routes[selected], plan.heatmap.hours[0] + hour * 3600),
  )
  useRouteLabels(map, plan?.routes, selected, onSelect)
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

function source(map: MapLibre, id: string): GeoJSONSource {
  return map.getSource(id) as GeoJSONSource
}
