import Autocomplete from '@mui/material/Autocomplete'
import TextField from '@mui/material/TextField'
import { useEffect, useState } from 'react'
import { searchPlaces, type Place } from './api'

interface Props {
  label: string
  value: Place | null
  error?: string
  onChange: (place: Place | null) => void
}

const TYPING_PAUSE_MS = 250

export default function PlaceField({ label, value, error, onChange }: Props) {
  const [input, setInput] = useState('')
  const [options, setOptions] = useState<Place[]>([])
  const [status, setStatus] = useState<'idle' | 'loading' | 'failed'>('idle')
  const query = input.trim()
  const settled = query.length < 2 || query === value?.name

  useEffect(() => {
    if (settled) return
    const request = new AbortController()
    const timer = setTimeout(async () => {
      setStatus('loading')
      try {
        setOptions(await searchPlaces(query, request.signal))
        setStatus('idle')
      } catch {
        if (!request.signal.aborted) setStatus('failed')
      }
    }, TYPING_PAUSE_MS)
    return () => {
      clearTimeout(timer)
      request.abort()
    }
  }, [query, settled])

  return (
    <Autocomplete
      value={value}
      options={settled ? [] : options}
      loading={!settled && status === 'loading'}
      forcePopupIcon={false}
      filterOptions={(all) => all}
      getOptionLabel={(place) => place.name}
      getOptionKey={(place) => `${place.lat},${place.lon}`}
      isOptionEqualToValue={(a, b) => a.lat === b.lat && a.lon === b.lon}
      noOptionsText={
        settled
          ? 'Type a city or town'
          : status === 'failed'
            ? 'Place search failed. Keep typing to retry.'
            : 'No place found'
      }
      onInputChange={(_, text) => setInput(text)}
      onChange={(_, place) => onChange(place)}
      renderInput={(params) => (
        <TextField {...params} label={label} error={Boolean(error)} helperText={error} />
      )}
    />
  )
}
