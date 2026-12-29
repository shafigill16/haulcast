import Box from '@mui/material/Box'
import Paper from '@mui/material/Paper'
import Slider from '@mui/material/Slider'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { LEVELS, RISK } from './risk'
import { duration, timeIn } from './trip'

interface Props {
  hour: number
  /** Unix seconds. */
  departure: number
  timezone: string
  onChange: (hour: number) => void
}

const MARKS = [0, 12, 24, 36, 48].map((value) => ({ value, label: `${value} h` }))

export default function ForecastSlider({ hour, departure, timezone, onChange }: Props) {
  const shown = timeIn(timezone, departure + hour * 3600)
  const after = Number.isInteger(hour) ? `${hour} h` : duration(hour * 3600)
  return (
    <Paper
      elevation={3}
      sx={{
        position: 'absolute',
        left: { xs: 8, md: 16 },
        right: { xs: 8, md: 16 },
        bottom: { xs: 44, md: 28 },
        mx: 'auto',
        maxWidth: 680,
        px: 3,
        pt: 1.5,
        pb: 1,
      }}
    >
      <Stack
        direction="row"
        sx={{ justifyContent: 'space-between', alignItems: 'baseline', columnGap: 2 }}
      >
        <Typography sx={{ fontWeight: 750 }}>{shown}</Typography>
        <Typography variant="body2" sx={{ color: 'text.secondary' }}>
          {hour === 0 ? 'At departure' : `${after} after departure`}
        </Typography>
      </Stack>
      <Slider
        aria-label="Forecast hour"
        getAriaValueText={(value) => timeIn(timezone, departure + value * 3600)}
        value={hour}
        min={0}
        max={48}
        step={0.25}
        marks={MARKS}
        onChange={(_, value) => onChange(value as number)}
        sx={{ '& .MuiSlider-thumb, & .MuiSlider-track': { transition: 'none' } }}
      />
      <Stack direction="row" sx={{ flexWrap: 'wrap', columnGap: 2, pb: 0.5 }}>
        <Typography variant="body2" sx={{ fontWeight: 650 }}>
          Weather risk
        </Typography>
        {LEVELS.map((level) => (
          <Typography
            key={level}
            variant="body2"
            sx={{ display: 'flex', alignItems: 'center', gap: 0.75 }}
          >
            <Box
              component="span"
              sx={{ width: 14, height: 10, borderRadius: 0.25, bgcolor: RISK[level].color }}
            />
            {RISK[level].label}
          </Typography>
        ))}
      </Stack>
    </Paper>
  )
}
