import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Link from '@mui/material/Link'
import Typography from '@mui/material/Typography'
import { useCallback, useEffect, useRef, useState } from 'react'
import { planTrip, type Checkpoint, type Plan, type TripRequest } from './api'
import RouteCard from './RouteCard'
import TripForm from './TripForm'
import TripMap from './TripMap'
import Verdict from './Verdict'
import { linkFor, tripFrom } from './link'

export default function App() {
  // The trip the form starts from. A new object starts the form afresh with its values.
  const [start, setStart] = useState(() => tripFrom(window.location.search))
  // The trip behind the plan on screen.
  const [planned, setPlanned] = useState<TripRequest | null>(null)
  const [plan, setPlan] = useState<Plan | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [selected, setSelected] = useState(0)
  const [hovered, setHovered] = useState<Checkpoint | null>(null)

  const compare = useCallback(async (trip: TripRequest) => {
    setBusy(true)
    setError(null)
    try {
      const next = await planTrip(trip)
      setHovered(null)
      setSelected(0)
      setPlan(next)
      setPlanned(trip)
      window.history.replaceState(null, '', linkFor(trip))
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Planning failed. Try again.')
    } finally {
      setBusy(false)
    }
  }, [])

  // A shared link plans its trip at once, and only once.
  const linked = useRef(start)
  useEffect(() => {
    if (linked.current) void compare(linked.current)
    linked.current = null
  }, [compare])

  function changeDeparture(departure: string) {
    if (!planned) return
    const trip = { ...planned, departure }
    setStart(trip)
    void compare(trip)
  }

  return (
    <Box
      sx={{
        display: 'grid',
        height: { md: '100dvh' },
        gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: '430px minmax(0, 1fr)' },
        gridTemplateRows: { xs: 'auto 70dvh auto', md: '1fr' },
      }}
    >
      {/* One scrolling column on a desk; on a phone the map sits between its two parts. */}
      <Box
        sx={{
          display: { xs: 'contents', md: 'block' },
          overflowY: 'auto',
          minHeight: 0,
          bgcolor: 'background.paper',
        }}
      >
        <Box component="header" sx={{ bgcolor: 'background.paper', px: 2.5, pt: 2.5, pb: 2 }}>
          <Typography variant="h1" sx={{ color: 'primary.main' }}>
            Haulcast
          </Typography>
          <Typography variant="body2" sx={{ color: 'text.secondary', mb: 2 }}>
            Truck routes compared by the weather on the way.
          </Typography>
          <TripForm key={start?.departure} initial={start} busy={busy} onSubmit={compare} />
          {error && (
            <Alert severity="error" sx={{ mt: 1.5 }}>
              {error}
            </Alert>
          )}
        </Box>

        <Box component="section" aria-label="Routes" sx={{ order: 3, bgcolor: 'background.paper' }}>
          {plan && (
            <>
              <Verdict
                key={planned?.departure}
                plan={plan}
                busy={busy}
                onDeparture={changeDeparture}
              />
              {plan.routes.map((route, index) => (
                <RouteCard
                  key={route.rank}
                  route={route}
                  selected={index === selected}
                  onSelect={setSelected}
                  onHover={setHovered}
                />
              ))}
              <Typography
                variant="body2"
                sx={{
                  color: 'text.secondary',
                  px: 2.5,
                  py: 2,
                  borderTop: 1,
                  borderColor: 'divider',
                }}
              >
                Routes: {plan.routing}. Weather:{' '}
                <Link href="https://open-meteo.com/">Open-Meteo</Link>, one forecast about every{' '}
                {plan.weather_grid_miles} miles.
              </Typography>
            </>
          )}
        </Box>
      </Box>

      <Box component="main" sx={{ order: 2, position: 'relative', minHeight: 0 }}>
        <TripMap plan={plan} selected={selected} hovered={hovered} onSelect={setSelected} />
      </Box>
    </Box>
  )
}
