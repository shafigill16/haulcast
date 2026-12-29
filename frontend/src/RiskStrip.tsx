import Box from '@mui/material/Box'
import Tooltip from '@mui/material/Tooltip'
import type { Checkpoint } from './api'
import { RISK } from './risk'
import { localTime, strip } from './trip'

interface Props {
  checkpoints: Checkpoint[]
  onHover: (checkpoint: Checkpoint | null) => void
}

/** The whole route as one bar, start to finish, coloured by the risk on arrival at each mile. */
export default function RiskStrip({ checkpoints, onHover }: Props) {
  return (
    <Box
      role="img"
      aria-label="Weather risk along the route, from start to finish"
      onMouseLeave={() => onHover(null)}
      sx={{ display: 'flex', height: 26, borderRadius: 0.5, overflow: 'hidden' }}
    >
      {strip(checkpoints).map(({ from, to, checkpoint }) => (
        <Tooltip
          key={checkpoint.mile}
          disableInteractive
          title={`Mile ${Math.round(checkpoint.mile)}, ${localTime(checkpoint.eta)}: ${RISK[checkpoint.level].label}`}
        >
          <Box
            onMouseEnter={() => onHover(checkpoint)}
            sx={{
              flex: `${to - from} 0 0`,
              bgcolor: RISK[checkpoint.level].color,
              '&:hover': { boxShadow: 'inset 0 0 0 2px #14232c' },
            }}
          />
        </Tooltip>
      ))}
    </Box>
  )
}
