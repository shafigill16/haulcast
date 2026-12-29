import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import App from './App'
import { plan } from './test/fixtures'
import { nextHour } from './trip'

// WebGL does not exist in jsdom. The map is checked in a real browser.
vi.mock('./MapView', () => ({ default: () => <div data-testid="map" /> }))

const places = [{ name: 'Denver, Colorado, US', lat: 39.7, lon: -105, timezone: 'America/Denver' }]
const chicago = [
  { name: 'Chicago, Illinois, US', lat: 41.9, lon: -87.6, timezone: 'America/Chicago' },
]

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status })
}

let answer: () => Response
let sent: unknown

beforeEach(() => {
  window.history.replaceState(null, '', '/')
  answer = () => json(plan)
  sent = null
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init?: RequestInit) => {
      if (url.startsWith('/api/places')) return json(url.includes('Chic') ? chicago : places)
      sent = JSON.parse(String(init?.body))
      return answer()
    }),
  )
})

async function choose(label: string, text: string, option: RegExp) {
  await userEvent.type(screen.getByRole('combobox', { name: label }), text)
  await userEvent.click(await screen.findByRole('option', { name: option }))
}

async function submit() {
  await choose('From', 'Denver', /Denver/)
  await choose('To', 'Chicago', /Chicago/)
  fireEvent.change(screen.getByLabelText('Departure'), { target: { value: '2027-01-02T08:00' } })
  await userEvent.click(screen.getByRole('button', { name: 'Compare routes' }))
}

it('sends the trip and shows the recommended route first', async () => {
  render(<App />)
  await submit()
  const routes = await screen.findAllByRole('article')
  expect(routes).toHaveLength(2)
  expect(within(routes[0]).getByText('Recommended')).toBeInTheDocument()
  expect(screen.getByText('It has no Severe miles.')).toBeInTheDocument()
  expect(sent).toMatchObject({
    origin: places[0],
    destination: chicago[0],
    departure: '2027-01-02T08:00',
    interval_miles: 25,
  })
})

it('shows the server message when planning fails', async () => {
  answer = () => json({ detail: 'The weather service is busy.' }, 502)
  render(<App />)
  await submit()
  expect(await screen.findByRole('alert')).toHaveTextContent('The weather service is busy.')
})

it('starts the departure at the next hour where the trip starts', async () => {
  render(<App />)
  await choose('From', 'Denver', /Denver/)
  expect(screen.getByLabelText('Departure')).toHaveValue(nextHour('America/Denver'))
})

it('does not send a trip without places', async () => {
  render(<App />)
  await userEvent.click(screen.getByRole('button', { name: 'Compare routes' }))
  expect(await screen.findByText('Choose a starting place from the list.')).toBeInTheDocument()
  expect(sent).toBeNull()
})

it('moves the forecast hour with the slider', async () => {
  render(<App />)
  await submit()
  const slider = await screen.findByRole('slider', { name: 'Forecast hour' })
  fireEvent.change(slider, { target: { value: 12 } })
  await waitFor(() => expect(screen.getByText('12 h after departure')).toBeInTheDocument())
  expect(slider).toHaveAttribute('aria-valuetext', expect.stringMatching(/[AP]M$/))
})

it('lists every checkpoint of a route on request', async () => {
  render(<App />)
  await submit()
  const [first] = await screen.findAllByRole('article')
  await userEvent.click(within(first).getByRole('button', { name: 'Show checkpoints' }))
  expect(within(first).getAllByRole('row')).toHaveLength(3)
})

it('plans the better departure on request', async () => {
  const text = 'Leave Thu 3:00 AM instead for a route with no Severe or High miles.'
  answer = () => json({ ...plan, better_departure: { departure: '2027-01-03T03:00', text } })
  render(<App />)
  await submit()
  expect(await screen.findByText(text)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Plan this departure' }))
  await waitFor(() => expect(sent).toMatchObject({ departure: '2027-01-03T03:00' }))
  expect(screen.getByLabelText('Departure')).toHaveValue('2027-01-03T03:00')
  expect(screen.getByRole('combobox', { name: 'From' })).toHaveValue(places[0].name)
})

it('has nothing to click when no departure helps', async () => {
  answer = () =>
    json({ ...plan, better_departure: { departure: null, text: 'No departure helps.' } })
  render(<App />)
  await submit()
  expect(await screen.findByText('No departure helps.')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Plan this departure' })).toBeNull()
})

it('plans the trip in a shared link at once', async () => {
  const { unmount } = render(<App />)
  await submit()
  await screen.findAllByRole('article')
  const first = sent
  unmount()
  sent = null
  render(<App />)
  await screen.findAllByRole('article')
  expect(sent).toEqual(first)
  expect(screen.getByRole('combobox', { name: 'To' })).toHaveValue(chicago[0].name)
})

it('copies the link of the trip on screen', async () => {
  const user = userEvent.setup()
  render(<App />)
  await submit()
  await user.click(await screen.findByRole('button', { name: 'Copy link' }))
  expect(await navigator.clipboard.readText()).toBe(window.location.href)
  expect(screen.getByRole('button', { name: 'Link copied' })).toBeInTheDocument()
})
