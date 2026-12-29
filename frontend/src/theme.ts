import { createTheme } from '@mui/material/styles'

export const theme = createTheme({
  palette: {
    primary: { main: '#1f4e8c' },
    text: { primary: '#14232c', secondary: '#4c5f6a' },
    background: { default: '#e6ecef', paper: '#ffffff' },
    divider: '#d3dce1',
    error: { main: '#b3202c' },
  },
  shape: { borderRadius: 6 },
  typography: {
    // Overpass is drawn from the lettering on US highway signs.
    fontFamily: '"Overpass Variable", "Segoe UI", sans-serif',
    h1: { fontSize: '1.5rem', fontWeight: 800, letterSpacing: '-0.01em' },
    h2: { fontSize: '1.25rem', fontWeight: 750, lineHeight: 1.25 },
    body2: { fontSize: '0.9rem', lineHeight: 1.45 },
    button: { textTransform: 'none', fontWeight: 700, fontSize: '1rem' },
  },
  components: {
    MuiCssBaseline: { styleOverrides: { body: { fontVariantNumeric: 'tabular-nums' } } },
    MuiButton: { defaultProps: { disableElevation: true } },
    MuiTextField: { defaultProps: { size: 'small', fullWidth: true } },
  },
})
