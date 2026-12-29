import { useState } from 'react'
import type { Checkpoint, Plan } from './api'
import ForecastSlider from './ForecastSlider'
import MapView from './MapView'

interface Props {
  plan: Plan | null
  selected: number
  hovered: Checkpoint | null
  onSelect: (index: number) => void
}

/** Holds the forecast hour, so dragging the slider redraws the map and nothing else. */
export default function TripMap({ plan, ...map }: Props) {
  const [hour, setHour] = useState(0)
  const [shown, setShown] = useState(plan)
  if (plan !== shown) {
    setShown(plan)
    setHour(0)
  }

  return (
    <>
      <MapView plan={plan} hour={hour} {...map} />
      {plan && (
        <ForecastSlider
          hour={hour}
          departure={plan.heatmap.hours[0]}
          timezone={plan.timezone}
          onChange={setHour}
        />
      )}
    </>
  )
}
