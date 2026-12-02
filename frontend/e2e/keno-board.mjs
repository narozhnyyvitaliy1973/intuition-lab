// Screenshots of the KENO board with probability cells. The API calls that would start a
// session are mocked in the browser, so the device is never used.
// Usage: node e2e/keno-board.mjs <base-url> <dir>
import { chromium } from 'playwright-core'

const [base, dir] = [process.argv[2], process.argv[3]]
const browser = await chromium.launch({ channel: 'msedge', headless: true })
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
const plan = ['1', '2', '20', '45', '70']
let i = 0
const state = () => ({
  running: true, session_id: null, phase: 'stimulus', n: 70, attempts: i + 1, revealed: 0,
  seconds_left: 0, message: 'Just look. Keep still.',
  stimulus: { id: `b${i}`, n: i + 1, outcome: 'ITEM', variant: 0, kind: 'n', text: plan[i] },
  stimulus_s: 60, results: [], stabilization_us: [], test_segments: [], probe: null, lotto: null,
  stop_requested: false,
})
await page.route('**/api/keno', (r) => (r.request().method() === 'POST' ? r.fulfill({ json: state() }) : r.continue()))
await page.route('**/api/series', (r) => r.fulfill({ json: state() }))
await page.goto(base)
await page.getByRole('navigation').getByRole('button', { name: 'KENO', exact: true }).click()
await page.getByRole('button', { name: 'Start KENO session' }).click()
for (i = 0; i < plan.length; i++) {
  await page.waitForTimeout(1800)
  const cells = await page.locator('.cell:visible').evaluateAll((els) =>
    els.map((e) => `${e.getAttribute('aria-label')}`))
  console.log(`ball ${plan[i]}: ${cells.join(', ')}`)
  await page.screenshot({ path: `${dir}/board-${plan[i]}.png` })
}
await browser.close()
