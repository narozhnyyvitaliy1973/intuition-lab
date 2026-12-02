// Screenshots of every stimulus variant (RED 0-3, BLACK). The series API is mocked in the
// browser, so no device or recording is involved. Usage: node e2e/stimuli-shots.mjs <base-url> <dir>
import { chromium } from 'playwright-core'

const base = process.argv[2] ?? 'http://127.0.0.1:8765'
const shots = process.argv[3] ?? '.'
const browser = await chromium.launch({ channel: 'msedge', headless: true })
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
const plan = [['RED', 0], ['RED', 1], ['RED', 2], ['RED', 3], ['BLACK', 0]]
let current = 0
const state = () => ({
  running: true, session_id: null, phase: 'stimulus', n: 10, attempts: current, revealed: 0, seconds_left: 0,
  message: 'Keep still', stimulus: { id: `s${current}`, n: current, outcome: plan[current][0], variant: plan[current][1] },
  stimulus_s: 30, results: [], stabilization_us: [], test_segments: [], probe: null, stop_requested: false,
})
await page.route('**/api/lab/stimulus-test', (r) => r.fulfill({ json: state() }))
await page.route('**/api/series', (r) => r.fulfill({ json: state() }))
await page.goto(base)
await page.getByRole('button', { name: 'Stimulus test' }).click()
for (current = 0; current < plan.length; current++) {
  await page.waitForTimeout(900)
  const label = await page.locator('[aria-label^="Stimulus "]').getAttribute('aria-label')
  const [o, v] = plan[current]
  await page.screenshot({ path: `${shots}/stim-${o}-${v}.png` })
  console.log(`${o} v${v}: ${label}`)
}
await browser.close()
