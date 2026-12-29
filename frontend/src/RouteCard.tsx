import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Collapse from '@mui/material/Collapse'
import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { memo, useState } from 'react'
import type { Checkpoint, Level, Route } from './api'
import { LEVELS, RISK } from './risk'
import RiskStrip from './RiskStrip'
import { duration, localTime, shortTime } from './trip'

interface Props {
  route: Route
  selected: boolean
  onSelect: (index: number) => void
  onHover: (checkpoint: Checkpoint | null) => void
}

export default memo(function RouteCard({ route, selected, onSelect, onHover }: Props) {
  const [open, setOpen] = useState(false)
  const recommended = route.rank === 1 && route.is_open
  const select = () => onSelect(route.rank - 1)
  const badge = recommended ? 'Recommended' : route.is_open ? null : 'No Travel'

  return (
    <Box
      component="article"
      aria-label={`Route ${route.rank}`}
      onClick={select}
      sx={{
        px: 2.5,
        py: 2,
        cursor: 'pointer',
        borderTop: 1,
        borderColor: 'divider',
        bgcolor: selected ? '#eef3f9' : 'transparent',
        boxShadow: selected ? 'inset 5px 0 0 #1f4e8c' : 'none',
      }}
    >
      <Stack
        direction="row"
        sx={{ justifyContent: 'space-between', alignItems: 'baseline', mb: 0.25 }}
      >
        <Typography variant="h2">
          <Box
            component="button"
            type="button"
            aria-pressed={selected}
            onClick={select}
            sx={{
              all: 'unset',
              cursor: 'pointer',
              '&:focus-visible': { outline: '3px solid #1f4e8c', outlineOffset: 3 },
            }}
          >
            Route {route.rank}: {duration(route.duration_s)}
          </Box>
        </Typography>
        {badge && (
          <Typography
            variant="body2"
            sx={{ fontWeight: 700, color: recommended ? 'primary.main' : RISK.NO_TRAVEL.color }}
          >
            {badge}
          </Typography>
        )}
      </Stack>
      <Typography variant="body2" sx={{ color: 'text.secondary', mb: 1.25 }}>
        {Math.round(route.distance_miles).toLocaleString('en-US')} miles, arrives{' '}
        {localTime(route.arrival)}
      </Typography>

      <RiskStrip checkpoints={route.checkpoints} onHover={onHover} />

      <Stack direction="row" sx={{ flexWrap: 'wrap', columnGap: 2, mt: 1 }}>
        {LEVELS.filter((level) => route.miles_by_level[level] > 0).map((level) => (
          <Miles key={level} level={level} miles={route.miles_by_level[level]} />
        ))}
      </Stack>

      <Button
        size="small"
        aria-expanded={open}
        onClick={(event) => {
          event.stopPropagation()
          setOpen(!open)
        }}
        sx={{ ml: -0.75, mt: 0.5, fontSize: '0.9rem' }}
      >
        {open ? 'Hide checkpoints' : 'Show checkpoints'}
      </Button>
      <Collapse in={open} unmountOnExit>
        <CheckpointTable checkpoints={route.checkpoints} onHover={onHover} />
      </Collapse>
    </Box>
  )
})

function Miles({ level, miles }: { level: Level; miles: number }) {
  return (
    <Typography variant="body2" sx={{ display: 'flex', alignItems: 'center', gap: 0.75 }}>
      <Box
        component="span"
        sx={{ width: 10, height: 10, borderRadius: 0.25, bgcolor: RISK[level].color }}
      />
      {Math.max(1, Math.round(miles)).toLocaleString('en-US')} mi {RISK[level].label}
    </Typography>
  )
}

function CheckpointTable({
  checkpoints,
  onHover,
}: Pick<Props, 'onHover'> & { checkpoints: Checkpoint[] }) {
  return (
    <Box sx={{ maxHeight: 320, overflow: 'auto', mt: 0.5 }} onMouseLeave={() => onHover(null)}>
      <Table size="small" stickyHeader sx={{ '& td, & th': { px: 0.75, fontSize: '0.82rem' } }}>
        <TableHead>
          <TableRow>
            <TableCell>Mile</TableCell>
            <TableCell>Arrival</TableCell>
            <TableCell>Wind, mph</TableCell>
            <TableCell>Rain, in/hr</TableCell>
            <TableCell>Snow, in/hr</TableCell>
            <TableCell>Risk</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {checkpoints.map((point) => (
            <TableRow key={point.mile} hover onMouseEnter={() => onHover(point)}>
              <TableCell>{Math.round(point.mile)}</TableCell>
              <TableCell sx={{ whiteSpace: 'nowrap' }}>{shortTime(point.eta)}</TableCell>
              <TableCell>{Math.round(point.wind_mph)}</TableCell>
              <TableCell>{point.rain_in_hr.toFixed(2)}</TableCell>
              <TableCell>{point.snow_in_hr.toFixed(1)}</TableCell>
              <TableCell>
                <Box
                  component="span"
                  sx={{
                    px: 0.75,
                    py: 0.25,
                    borderRadius: 0.5,
                    fontWeight: 700,
                    whiteSpace: 'nowrap',
                    bgcolor: RISK[point.level].color,
                    color: RISK[point.level].onColor,
                  }}
                >
                  {RISK[point.level].label}
                </Box>
                {point.reasons
                  .filter((reason) => reason.includes('load'))
                  .map((reason) => (
                    <div key={reason}>{reason}</div>
                  ))}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Box>
  )
}
