import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { Plan } from './api'

interface Props {
  plan: Plan
  busy: boolean
  onDeparture: (departure: string) => void
}

/** What to do: the reason for the best route, a better hour to leave if there is one, and the link. */
export default function Verdict({ plan, busy, onDeparture }: Props) {
  const [copied, setCopied] = useState<'no' | 'yes' | 'failed'>('no')
  const better = plan.better_departure

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(window.location.href)
      setCopied('yes')
    } catch {
      setCopied('failed')
    }
  }

  return (
    <Box sx={{ px: 2.5, py: 2, borderTop: 1, borderColor: 'divider' }}>
      <Typography sx={{ fontWeight: 600 }}>{plan.recommendation}</Typography>
      {better && <Typography sx={{ mt: 1 }}>{better.text}</Typography>}
      <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 1, mt: 1.25 }}>
        {better?.departure && (
          <Button
            variant="outlined"
            size="small"
            loading={busy}
            onClick={() => better.departure && onDeparture(better.departure)}
          >
            Plan this departure
          </Button>
        )}
        <Button size="small" onClick={copyLink} aria-live="polite">
          {copied === 'yes' ? 'Link copied' : 'Copy link'}
        </Button>
      </Stack>
      {copied === 'failed' && (
        <Typography variant="body2">Copy the address of this page instead.</Typography>
      )}
    </Box>
  )
}
