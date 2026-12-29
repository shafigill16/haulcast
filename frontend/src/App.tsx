import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { planTrip, type Checkpoint, type Plan, type TripRequest } from './api'
import ForecastSlider from './ForecastSlider'
import MapView from './MapView'
import RouteCard from './RouteCard'
import TripForm from './TripForm'
import { whyRecommended } from './trip'

export default function App() {
  const [plan, setPlan] = useState<Plan | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [selected, setSelected] = useState(0)
  const [hour, setHour] = useState(0)
  const [hovered, setHovered] = useState<Checkpoint | null>(null)

  async function compare(trip: TripRequest) {
    setBusy(true)
    setError(null)
    try {
      const next = await planTrip(trip)
      setHovered(null)
      setSelected(0)
      setHour(0)
      setPlan(next)
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Planning failed. Try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Box
      sx={{
        display: 'grid',
        height: { md: '100dvh' },
        gridTemplateColumns: { xs: '1fr', md: '430px 1fr' },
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
          <TripForm busy={busy} onSubmit={compare} />
          {error && (
            <Alert severity="error" sx={{ mt: 1.5 }}>
              {error}
            </Alert>
          )}
        </Box>

        <Box component="section" aria-label="Routes" sx={{ order: 3, bgcolor: 'background.paper' }}>
          {plan && (
            <>
              <Typography
                sx={{ px: 2.5, py: 2, borderTop: 1, borderColor: 'divider', fontWeight: 600 }}
              >
                {whyRecommended(plan.routes)}
              </Typography>
              {plan.routes.map((route, index) => (
                <RouteCard
                  key={route.rank}
                  route={route}
                  selected={index === selected}
                  onSelect={() => setSelected(index)}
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
                Routes: {plan.routing}. Weather: Open-Meteo, one forecast about every{' '}
                {plan.weather_grid_miles} miles.
              </Typography>
            </>
          )}
        </Box>
      </Box>

      <Box component="main" sx={{ order: 2, position: 'relative', minHeight: 0 }}>
        <MapView
          plan={plan}
          selected={selected}
          hour={hour}
          hovered={hovered}
          onSelect={setSelected}
        />
        {plan && (
          <ForecastSlider
            hour={hour}
            departure={plan.routes[0].checkpoints[0].eta}
            onChange={setHour}
          />
        )}
      </Box>
    </Box>
  )
}
