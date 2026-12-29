/** Things on the map that are page elements, not drawn layers. */
import type { Feature } from 'geojson'
import { Marker, type Map as MapLibre, type Popup } from 'maplibre-gl'
import { useEffect, useRef } from 'react'
import type { Checkpoint, Route } from '../api'
import { RISK } from '../risk'
import { duration, labelPlaces, localTime, shortTime } from '../trip'

/** A dot that follows a position: the truck, or the checkpoint under the mouse in the list. */
export function useMarker(
  map: MapLibre | null,
  kind: 'truck' | 'hover',
  at: [number, number] | null,
) {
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

/** A summary on each route, placed where it is away from the others. A click selects it. */
export function useRouteLabels(
  map: MapLibre | null,
  routes: Route[] | undefined,
  selected: number,
  onSelect: (index: number) => void,
) {
  useEffect(() => {
    if (!map || !routes) return
    const places = labelPlaces(routes)
    const markers = routes.map((route, index) => {
      const element = document.createElement('button')
      element.type = 'button'
      element.className = 'route-label'
      element.setAttribute('aria-pressed', String(index === selected))
      element.style.borderLeftColor = RISK[route.max_level].color
      element.append(
        line('strong', `Route ${route.rank}: ${duration(route.duration_s)}`),
        line('span', `${Math.round(route.distance_miles).toLocaleString('en-US')} mi`),
        line('span', `Arrives ${shortTime(route.arrival)}`),
        line('span', `Worst risk: ${RISK[route.max_level].label}`),
      )
      element.addEventListener('click', (event) => {
        event.stopPropagation()
        onSelect(index)
      })
      return new Marker({ element }).setLngLat(places[index]).addTo(map)
    })
    return () => markers.forEach((marker) => marker.remove())
  }, [map, routes, selected, onSelect])
}

function line(tag: 'strong' | 'span', text: string): HTMLElement {
  const element = document.createElement(tag)
  element.textContent = text
  return element
}

export function showPopup(map: MapLibre, popup: Popup, feature: Feature) {
  const point: Checkpoint = JSON.parse(feature.properties!.checkpoint)
  const lines = [
    `Route ${feature.properties!.route}, mile ${Math.round(point.mile)}: ${RISK[point.level].label} risk`,
    localTime(point.eta),
    `Wind ${Math.round(point.wind_mph)} mph${point.gust_mph === null ? '' : `, gusts ${Math.round(point.gust_mph)}`}`,
    `Rain ${point.rain_in_hr.toFixed(2)} in/hr`,
    `Snow ${point.snow_in_hr.toFixed(1)} in/hr`,
    ...(point.reasons.length ? [`Cause: ${point.reasons.join(', ')}`] : []),
  ]
  const body = document.createElement('div')
  body.className = 'checkpoint-popup'
  body.append(...lines.map((text, i) => line(i === 0 ? 'strong' : 'span', text)))
  popup.setLngLat([point.lon, point.lat]).setDOMContent(body).addTo(map)
}
