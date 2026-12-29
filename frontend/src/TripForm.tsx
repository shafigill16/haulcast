import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import InputAdornment from '@mui/material/InputAdornment'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Typography from '@mui/material/Typography'
import { memo, useState, type FormEvent } from 'react'
import type { Place, TripRequest } from './api'
import PlaceField from './PlaceField'
import { nextHour } from './trip'

interface Props {
  /** The trip to start from, for example from a shared link. */
  initial: TripRequest | null
  busy: boolean
  onSubmit: (trip: TripRequest) => void
}

type Errors = Partial<Record<'origin' | 'destination' | 'departure' | 'load', string>>

export default memo(function TripForm({ initial, busy, onSubmit }: Props) {
  const [origin, setOrigin] = useState<Place | null>(initial?.origin ?? null)
  const [destination, setDestination] = useState<Place | null>(initial?.destination ?? null)
  // Until the driver picks a time, it is the next hour on the clock at the origin.
  const [chosen, setChosen] = useState<string | null>(initial?.departure ?? null)
  const departure = chosen ?? nextHour(origin?.timezone)
  const [load, setLoad] = useState(String(initial?.load_lb ?? 35000))
  const [spacing, setSpacing] = useState<TripRequest['interval_miles']>(
    initial?.interval_miles ?? 25,
  )
  const [errors, setErrors] = useState<Errors>({})

  function submit(event: FormEvent) {
    event.preventDefault()
    const pounds = Number(load)
    const found: Errors = {}
    if (!origin) found.origin = 'Choose a starting place from the list.'
    if (!destination) found.destination = 'Choose a destination from the list.'
    if (!departure) found.departure = 'Choose a date and time.'
    if (load === '' || !Number.isInteger(pounds) || pounds < 0 || pounds > 100_000) {
      found.load = 'Enter 0 to 100,000 lb.'
    }
    setErrors(found)
    if (origin && destination && Object.keys(found).length === 0) {
      onSubmit({ origin, destination, departure, load_lb: pounds, interval_miles: spacing })
    }
  }

  return (
    <Stack component="form" noValidate onSubmit={submit} spacing={1.75}>
      <PlaceField label="From" value={origin} error={errors.origin} onChange={setOrigin} />
      <PlaceField
        label="To"
        value={destination}
        error={errors.destination}
        onChange={setDestination}
      />
      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '3fr 2fr' }, gap: 1.5 }}>
        <TextField
          label="Departure"
          type="datetime-local"
          value={departure}
          onChange={(event) => setChosen(event.target.value)}
          error={Boolean(errors.departure)}
          helperText={errors.departure ?? 'Local time at the start'}
          slotProps={{ inputLabel: { shrink: true } }}
        />
        <TextField
          label="Load weight"
          type="number"
          value={load}
          onChange={(event) => setLoad(event.target.value)}
          error={Boolean(errors.load)}
          helperText={errors.load}
          slotProps={{
            input: { endAdornment: <InputAdornment position="end">lb</InputAdornment> },
            htmlInput: { min: 0, max: 100_000, step: 500 },
          }}
        />
      </Box>
      <Stack direction="row" sx={{ alignItems: 'center', justifyContent: 'space-between' }}>
        <Typography id="interval-label" variant="body2">
          Check the weather every
        </Typography>
        <ToggleButtonGroup
          exclusive
          size="small"
          color="primary"
          value={spacing}
          aria-labelledby="interval-label"
          onChange={(_, value) => value && setSpacing(value)}
        >
          {([10, 25, 50] as const).map((miles) => (
            <ToggleButton
              key={miles}
              value={miles}
              sx={{ px: 1.75, py: 0.5, whiteSpace: 'nowrap' }}
            >
              {miles} mi
            </ToggleButton>
          ))}
        </ToggleButtonGroup>
      </Stack>
      <Button type="submit" variant="contained" size="large" loading={busy}>
        Compare routes
      </Button>
      {busy && (
        <Typography variant="body2" role="status" sx={{ color: 'text.secondary' }}>
          Finding routes and checking the weather. Cross-country trips can take 20 seconds.
        </Typography>
      )}
    </Stack>
  )
})
